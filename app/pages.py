from flask import Blueprint, render_template

bp = Blueprint("pages", __name__)


@bp.get("/")
def checkin_page():
    return render_template("checkin.html")
