"""Start the web UI and wire it to the backend API."""

from flask import Flask, render_template

from backend.api import api
from backend.analysis import TARGET_LIFT, ELBOW_MIN, ELBOW_MAX


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
app.register_blueprint(api)


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/video")
def video_page():
    return render_template("video.html", target_lift=TARGET_LIFT, low=ELBOW_MIN, high=ELBOW_MAX)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=False, threaded=False)
