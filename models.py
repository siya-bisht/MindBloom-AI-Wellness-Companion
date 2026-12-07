

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

from extensions import db


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)


    entries = db.relationship(
        'DiaryEntry',
        backref='author',
        lazy=True,
        cascade='all, delete-orphan'
    )
    mood_days = db.relationship(
        'MoodDay',
        backref='user',
        lazy=True,
        cascade='all, delete-orphan'
    )

    good_things = db.relationship(
        'GoodThing',
        backref='user',
        lazy=True,
        cascade='all, delete-orphan'
    )

    habits = db.relationship(
        'Habit',
        backref='owner',
        lazy=True,
        cascade='all, delete-orphan'
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class DiaryEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(150), nullable=False)
    content = db.Column(db.Text, nullable=False)
    ai_analysis = db.Column(db.Text, nullable=True)
    mood = db.Column(db.String(30), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )


class MoodDay(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    day_date = db.Column(db.Date, nullable=False)
    mood = db.Column(db.String(30), nullable=False)
    note = db.Column(db.Text, nullable=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            'user_id',
            'day_date',
            name='unique_user_mood_date'
        ),
    )


class GoodThing(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(150), nullable=False)
    content = db.Column(db.Text, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_favorite = db.Column(db.Boolean, default=False)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )


class Habit(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )

    completions = db.relationship(
        'HabitCompletion',
        backref='habit',
        lazy=True,
        cascade='all, delete-orphan'
    )


class HabitCompletion(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    completed_date = db.Column(db.Date, nullable=False)

    habit_id = db.Column(
        db.Integer,
        db.ForeignKey('habit.id'),
        nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            'habit_id',
            'completed_date',
            name='unique_habit_completion'
        ),
    )

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )
