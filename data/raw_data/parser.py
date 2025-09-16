import argparse
import csv
import json
import sys
import time
from typing import Dict, Iterable, List, Optional, Union

import requests


API_BASE = "https://api.hh.ru"
DEFAULT_HEADERS = {
    # Укажите понятный юзер-агент, чтобы поддержка могла вас идентифицировать при необходимости
    "User-Agent": "hh-parser-demo/1.0 (mail@mail.ru)"
}


class RateLimitError(Exception):
    pass


class HHClient:
    def __init__(self, user_agent: Optional[str] = None, timeout: int = 30):
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)
        if user_agent:
            self.session.headers["User-Agent"] = user_agent
        self.timeout = timeout

    def _sleep_for_rate_limit(self, resp: requests.Response, attempt: int):
        # Если вернулся 429, попробуем подождать согласно заголовку X-RateLimit-Reset
        reset = resp.headers.get("X-RateLimit-Reset")
        if reset is not None:
            try:
                wait = float(reset)
                if wait > 0:
                    time.sleep(wait)
                    return
            except ValueError:
                pass
        # Запасной экспоненциальный бэкофф
        time.sleep(min(2 ** attempt, 60))

    def _request(self, method: str, url: str, params: Optional[Dict] = None, max_retries: int = 5):
        for attempt in range(max_retries):
            resp = self.session.request(method, url, params=params, timeout=self.timeout)
            if resp.status_code == 429:
                self._sleep_for_rate_limit(resp, attempt)
                continue
            if 200 <= resp.status_code < 300:
                return resp
            # 5xx — подождать и повторить
            if 500 <= resp.status_code < 600:
                time.sleep(min(2 ** attempt, 30))
                continue
            # Прочие ошибки — бросаем
            resp.raise_for_status()
        raise RateLimitError("Превышено число попыток запросов к API.")

    def search_vacancies(
        self,
        text: Optional[str] = None,
        areas: Optional[List[int]] = None,
        per_page: int = 100,
        pages: int = 10,
        only_with_salary: bool = False,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        experience: Optional[str] = None,  # noExperience, between1And3, between3And6, moreThan6
        schedule: Optional[str] = None,    # fullDay, remote, shift, flexible, flyInFlyOut
        employment: Optional[str] = None,  # full, part, project, volunteer, probation
        order_by: str = "publication_time",
    ) -> Iterable[Dict]:
        """
        Генератор вакансий (короткие карточки). Для полного описания используйте get_vacancy(id).

        См. параметры: https://api.hh.ru/openapi/redoc#tag/Poisk-vakansij/operation/get-vacancies
        """
        params_base = {
            "text": text,
            "per_page": min(max(per_page, 1), 100),
            "only_with_salary": str(bool(only_with_salary)).lower(),
            "order_by": order_by,
        }
        if date_from:
            params_base["date_from"] = date_from  # формат ISO8601 или YYYY-MM-DD
        if date_to:
            params_base["date_to"] = date_to
        if experience:
            params_base["experience"] = experience
        if schedule:
            params_base["schedule"] = schedule
        if employment:
            params_base["employment"] = employment

        for page in range(pages):
            params = dict(params_base)
            params["page"] = page
            if areas:
                # API принимает либо один area, либо список area. Допустим несколько значений.
                # requests сам сформирует area=1&area=2&...
                params["area"] = areas

            resp = self._request("GET", f"{API_BASE}/vacancies", params=params)
            data = resp.json()
            items = data.get("items", [])
            for item in items:
                yield item
# Останавливаемся, если больше страниц нет
            found_pages = data.get("pages")
            if found_pages is not None and page >= (found_pages - 1):
                break
            if not items:
                break

    def get_vacancy(self, vacancy_id: Union[str, int]) -> Dict:
        resp = self._request("GET", f"{API_BASE}/vacancies/{vacancy_id}")
        return resp.json()

    def get_areas(self) -> List[Dict]:
        resp = self._request("GET", f"{API_BASE}/areas")
        return resp.json()


def flatten_vacancy_short(item: Dict) -> Dict:
    """
    Преобразует краткую карточку вакансии из поиска в плоский словарь.
    """
    salary = item.get("salary") or {}
    experience = (item.get("experience") or {}).get("name")
    employment = (item.get("employment") or {}).get("name")
    schedule = (item.get("schedule") or {}).get("name")

    return {
        "id": item.get("id"),
        "name": item.get("name"),
        "employer": (item.get("employer") or {}).get("name"),
        "it_accredited": (item.get("employer") or {}).get("accredited_it_employer"),
        "area": (item.get("area") or {}).get("name"),
        "salary_from": salary.get("from"),
        "salary_to": salary.get("to"),
        "salary_currency": salary.get("currency"),
        "published_at": item.get("published_at"),
        "experience": experience,
        "employment": employment,
        "schedule": schedule,
        "url": item.get("alternate_url"),
        "requirement": ((item.get("snippet") or {}).get("requirement")),
        "responsibility": ((item.get("snippet") or {}).get("responsibility")),
    }


def add_key_skills(client: HHClient, rows: List[Dict], sleep_between: float = 0.0) -> None:
    """
    Для каждой вакансии подтягивает полное описание (HTML) и поля ключевых навыков.
    """
    for r in rows:
        try:
            vid = r.get("id")
            if not vid:
                continue
            data = client.get_vacancy(vid)
            key_skills = [ks.get("name") for ks in (data.get("key_skills") or []) if ks and ks.get("name")]
            r["key_skills"] = key_skills
            if sleep_between > 0:
                time.sleep(sleep_between)
        except:
            r["key_skills"] = []
            continue


def save_csv(rows: List[Dict], path: str) -> None:
    if not rows:
        with open(path, "w", newline="", encoding="utf-8") as f:
            f.write("")
        return
    # Стабильный набор полей
    base_fields = [
        "id", "name", "employer", "it_accredited", "area",
        "salary_from", "salary_to", "salary_currency",
        "published_at", "experience", "employment", "schedule",
        "url", "requirement", "responsibility", "description", "key_skills",
    ]
    # Убедимся, что все ключи есть (даже если None)
    for r in rows:
        for k in base_fields:
            r.setdefault(k, None)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=base_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def save_json(rows: List[Dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

def parse_args(argv: Optional[List[str]] = None):
    p = argparse.ArgumentParser(description="Парсер вакансий hh.ru через официальный API")
    p.add_argument("--text", type=str, help="Поисковый запрос, например: Python разработчик")
    p.add_argument("--area", type=int, action="append", help="ID региона (можно несколько флагов --area)")
    p.add_argument("--pages", type=int, default=5, help="Сколько страниц просматривать (0..N-1)")
    p.add_argument("--per-page", type=int, default=100, help="Вакансий на странице (макс 100)")
    p.add_argument("--only-with-salary", action="store_true", help="Только вакансии с указанной зарплатой")
    p.add_argument("--date-from", type=str, help="Дата/время начала (YYYY-MM-DD или ISO8601)")
    p.add_argument("--date-to", type=str, help="Дата/время конца (YYYY-MM-DD или ISO8601)")
    p.add_argument("--experience", type=str, choices=["noExperience", "between1And3", "between3And6", "moreThan6"])
    p.add_argument("--schedule", type=str, choices=["fullDay", "remote", "shift", "flexible", "flyInFlyOut"])
    p.add_argument("--employment", type=str, choices=["full", "part", "project", "volunteer", "probation"])
    p.add_argument("--details", action="store_true", help="Подтягивать полное описание и ключевые навыки")
    p.add_argument("--details-sleep", type=float, default=0.0, help="Пауза между запросами деталей (сек)")
    p.add_argument("--outfile", type=str, default="vacancies.csv", help="Путь к файлу результата")
    p.add_argument("--format", type=str, choices=["csv", "json"], default="csv", help="Формат сохранения")
    p.add_argument("--user-agent", type=str, help="Переопределить User-Agent")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    client = HHClient(user_agent=args.user_agent)

    rows: List[Dict] = []
    for item in client.search_vacancies(
        text=args.text,
        areas=args.area,
        per_page=args.per_page,
        pages=args.pages,
        only_with_salary=args.only_with_salary,
        date_from=args.date_from,
        date_to=args.date_to,
        experience=args.experience,
        schedule=args.schedule,
        employment=args.employment,
    ):
        rows.append(flatten_vacancy_short(item))

    if args.details and rows:
        add_key_skills(client, rows, sleep_between=args.details_sleep)

    if args.format == "csv":
        save_csv(rows, args.outfile)
    else:
        save_json(rows, args.outfile)

    print(f"Сохранено {len(rows)} вакансий в {args.outfile}")
    return 0


if __name__ == "__main__":
    sys.exit(main())