# 🎬 Movie Collection App

A Flask web app to track and rate your favourite movies, powered by the TMDB API.

## Setup

### 1. Clone the repo
```bash
git clone https://github.com/your-username/your-repo.git
cd your-repo
```

### 2. Create a virtual environment
```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Mac/Linux
source .venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Create your `.env` file
Create a `.env` file in the project root with the following:
```
TMDB_API_KEY=your_tmdb_api_key_here
FLASK_SECRET_KEY=any_random_secret_string
```

> Get a free TMDB API key at https://www.themoviedb.org/settings/api

### First uncomment this:
```
  with app.app_context():
     db.drop_all()
     db.create_all()
and after first run comment this out again.
```

### 5. Run the app
```bash
python main.py
```

