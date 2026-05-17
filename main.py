from flask import Flask, render_template, redirect, url_for, request
from flask_bootstrap import Bootstrap5
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import Integer, String, Float
from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, FloatField
from wtforms.validators import DataRequired
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dotenv import load_dotenv
import requests
import os

# ── Load environment variables from .env ──────────────────────────────────────
load_dotenv()

API_KEY        = os.getenv("TMDB_API_KEY")
SECRET_KEY     = os.getenv("FLASK_SECRET_KEY")
MOVIE_ENDPOINT = "https://api.themoviedb.org/3/movie"
IMAGE_ENDPOINT = "https://image.tmdb.org/t/p/w500"

# ── App setup ─────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
Bootstrap5(app)

# ── Database setup ────────────────────────────────────────────────────────────
db_path = os.path.join(app.instance_path, "movie-collection.db")
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "connect_args": {"check_same_thread": False, "timeout": 15}
}

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)
db.init_app(app)

# ── Model ─────────────────────────────────────────────────────────────────────
class Movie(db.Model):
    id:          Mapped[int]   = mapped_column(Integer, primary_key=True)
    title:       Mapped[str]   = mapped_column(String(250), nullable=False, unique=True)
    year:        Mapped[int]   = mapped_column(Integer, nullable=False)
    description: Mapped[str]   = mapped_column(String(700), nullable=False)
    rating:      Mapped[float] = mapped_column(Float)
    ranking:     Mapped[int]   = mapped_column(Integer)
    review:      Mapped[str]   = mapped_column(String(300))
    img_url:     Mapped[str]   = mapped_column(String(300), nullable=False)

# Uncomment once to create tables, then re-comment:
# with app.app_context():
#     db.drop_all()
#     db.create_all()

# ── Requests session with retry + proper headers ──────────────────────────────
def get_tmdb_session() -> requests.Session:
    """Returns a requests Session pre-configured for TMDB with retries."""
    session = requests.Session()

    retry = Retry(
        total=3,
        backoff_factor=1,                          # waits 1s, 2s, 4s between retries
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)

    session.headers.update({
        "User-Agent": "MovieCollectionApp/1.0",
        "Accept":     "application/json",
    })
    return session

# ── Forms ─────────────────────────────────────────────────────────────────────
class AddMovieForm(FlaskForm):
    title  = StringField("Movie Title", validators=[DataRequired()])
    submit = SubmitField("Add Movie")

class EditMovieForm(FlaskForm):
    rating = FloatField("Your rating out of 10 e.g. 7.5", validators=[DataRequired()])
    review = StringField("Your Review",                    validators=[DataRequired()])
    submit = SubmitField("Submit")

# ── DB helpers ────────────────────────────────────────────────────────────────
def read_all_data():
    with app.app_context():
        result     = db.session.execute(db.select(Movie).order_by(Movie.rating.desc()))
        all_movies = result.scalars().all()
        for i, movie in enumerate(all_movies, start=1):
            movie.ranking = i
        return all_movies

def edit_info(movie_id, rating, review):
    with app.app_context():
        movie = db.session.execute(
            db.select(Movie).where(Movie.id == movie_id)
        ).scalar()
        movie.rating = rating
        movie.review = review
        db.session.commit()

def get_movie_info(movie_id):
    with app.app_context():
        return db.session.execute(
            db.select(Movie).where(Movie.id == movie_id)
        ).scalar()

def add_movie(title, overview, year, img_url):
    with app.app_context():
        new_movie = Movie(
            title=title,
            description=overview,
            year=year,
            img_url=img_url,
            rating=0.0,
            ranking=0,
            review="",
        )
        db.session.add(new_movie)
        db.session.commit()
        return new_movie.id

# ── Routes ────────────────────────────────────────────────────────────────────
@app.route("/")
def home():
    movies = read_all_data()
    return render_template("index.html", movies=movies)


@app.route("/edit", methods=["GET", "POST"])
def edit():
    form     = EditMovieForm()
    movie_id = request.args.get("movie_id")

    if request.method == "POST" and form.validate_on_submit():
        edit_info(
            movie_id=movie_id,
            rating=form.data["rating"],
            review=form.data["review"],
        )
        return redirect(url_for("home"))

    movie = get_movie_info(movie_id)
    return render_template("edit.html", movie=movie, form=form)


@app.route("/delete")
def delete():
    movie_id       = request.args.get("movie_id")
    movie_to_delete = db.get_or_404(Movie, movie_id)
    db.session.delete(movie_to_delete)
    db.session.commit()
    return redirect(url_for("home"))


@app.route("/add", methods=["GET", "POST"])
def add():
    form = AddMovieForm()

    if request.method == "POST" and form.validate_on_submit():
        title  = form.data["title"]
        params = {
            "api_key":       API_KEY,
            "query":         title,
            "include_adult": "false",
            "language":      "en-US",
            "page":          "1",
        }

        try:
            session  = get_tmdb_session()
            response = session.get(
                "https://api.themoviedb.org/3/search/movie",
                params=params,
            )
            response.raise_for_status()
            res = response.json()
        except requests.exceptions.ConnectionError:
            return "Could not connect to TMDB. Check your internet connection.", 503
        except requests.exceptions.HTTPError as e:
            return f"TMDB API error: {e}", 502

        return render_template("select.html", movies=res["results"])

    return render_template("add.html", form=form)


@app.route("/find")
def find():
    movie_tmdb_id = request.args.get("movie_tmdb_id")

    try:
        session  = get_tmdb_session()
        response = session.get(
            f"{MOVIE_ENDPOINT}/{movie_tmdb_id}",
            params={"api_key": API_KEY},
        )
        response.raise_for_status()
        res = response.json()
    except requests.exceptions.ConnectionError:
        return "Could not connect to TMDB. Please try again.", 503
    except requests.exceptions.HTTPError as e:
        return f"TMDB API error: {e}", 502

    title    = res["title"]
    overview = res["overview"]
    year     = res["release_date"].split("-")[0]
    img_url  = f"{IMAGE_ENDPOINT}{res['poster_path']}"

    movie_id = add_movie(title=title, overview=overview, year=year, img_url=img_url)
    return redirect(url_for("edit", movie_id=movie_id))


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=True)