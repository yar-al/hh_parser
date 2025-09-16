import subprocess
import os

# Hardcoded array of search terms
search_terms = [
    "Software Developer",
    "Systems Administrator",
    "Network Engineer",
    "DevOps Engineer",
    "Cloud Architect",
    "Data Scientist",
    "Cybersecurity Analyst",
    "IT Support Specialist",
    "Database Administrator",
    "Machine Learning Engineer",
    "Full Stack Developer",
    "IT Project Manager",
    "Business Analyst",
    "QA Engineer",
    "Site Reliability Engineer",
    "Technical Consultant",
    "UI/UX Designer",
    "Data Engineer",
    "AI Research Scientist"
]

# Base command template
base_command = [
    "python3.13", "parser.py",
    "--only-with-salary",
    "--details",
    "--format", "csv"
]

# Process each search term
for term in search_terms:
    # Create filename from search term (replace spaces with underscores)
    filename = f"{term.replace(' ', '_')}.csv"
    
    # Build command with current term
    command = base_command + [
        "--text", "\"" + term + "\"",
        "--outfile", filename
    ]
    
    # Print command for verification
    print(f"Running: {' '.join(command)}")
    
    # Execute the command
    try:
        subprocess.run(command, check=True)
        print(f"Successfully processed: {term}")
    except subprocess.CalledProcessError as e:
        print(f"Error processing {term}: {e}")
    except FileNotFoundError:
        print("Error: python3.13 or parser.py not found. Make sure they're available.")
        break

print("Processing complete.")