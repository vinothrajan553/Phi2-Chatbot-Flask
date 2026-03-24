# Chatbot Project

This is a Flask-based chatbot application using `psycopg2` for database management and `transformers` for AI responses.

## Project Structure
```text
.
├── static/          # CSS and static assets
├── templates/       # HTML files (login, register, chat)
├── app.py           # Main Flask application logic
├── requirements.txt # List of python dependencies
├── .env             # Database & Secret keys (Local only)
├── .gitignore       # Git ignore rules
└── README.md        # Project documentation
```

## Setup Instructions

### 1. Create a Virtual Environment
If you haven't already, create a virtual environment:
```powershell
python -m venv env
```

### 2. Activate the Virtual Environment

#### PowerShell
```powershell
.\env\Scripts\activate
```

#### CMD
```cmd
env\Scripts\activate
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 4. Environment Variables
Create a file named `.env` in the root directory and add your credentials:
```text
FLASK_SECRET_KEY=your_secret_key
DB_HOST=localhost
DB_NAME=chatbot_db
DB_USER=postgres
DB_PASSWORD=your_password
```

### 5. Run the Application
```powershell
python app.py
```

## Sensitive Information
> [!IMPORTANT]
> Do NOT upload the `.env` file to GitHub. It is already included in `.gitignore`.


Demo video:
demo video link: 
https://drive.google.com/file/d/1BiK-Wc3vjejWUNn9hVZE3KFhFaPnedME/view?usp=sharing