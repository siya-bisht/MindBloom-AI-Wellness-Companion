
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from config import Config
from extensions import db, login_manager
from models import User, DiaryEntry, MoodDay, GoodThing, Habit, HabitCompletion, ChatMessage
import calendar
import requests
import os
from datetime import date

app = Flask(__name__)
app.config.from_object(Config)
def call_groq(messages, timeout=120):
    """Send a chat request to Groq when GROQ_API_KEY is configured."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured.")

    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json={
            "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b"),
            "messages": messages
        },
        timeout=timeout
    )
    response.raise_for_status()
    result = response.json()
    return result["choices"][0]["message"]["content"]


def analyze_mood(entry_text):
    system_prompt = """
You are MindBloom's gentle and supportive AI mood analyst.

Analyze the personal diary entry and respond in a simple, warm and visually clean format.

Include:
1. Main emotion expressed: identify the strongest emotion.
2. Other emotions present: mention additional emotions you notice.
3. Emotional tone: briefly describe the overall emotional tone.
4. End with a short, personal and supportive message. Do not add a heading for this final message.

Formatting rules:
- Do not use asterisks or Markdown.
- Use simple headings and normal text.
- Keep the response warm, natural and easy to read.
- Do not diagnose mental health conditions.
- Do not make assumptions beyond the diary entry.
- Be empathetic, gentle and non-judgmental.
"""

    try:
        if os.environ.get("GROQ_API_KEY"):
            return call_groq([
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Diary entry:\\n{entry_text}"}
            ])

        response = requests.post(
            os.environ.get("OLLAMA_GENERATE_URL", "http://localhost:11434/api/generate"),
            json={
                "model": os.environ.get("OLLAMA_MODEL", "llama3.2:3b"),
                "prompt": f"{system_prompt}\\n\\nDiary entry:\\n{entry_text}",
                "stream": False
            },
            timeout=120
        )
        response.raise_for_status()
        return response.json().get("response", "Unable to analyse this entry.")

    except (requests.exceptions.RequestException, KeyError, IndexError, TypeError):
        return "Mood analysis is temporarily unavailable. Please try again later."


def get_companion_response(message, conversation_history):
    system_prompt = """
You are MindBloom's gentle and supportive AI Companion.

Your purpose is to listen, understand and support the user.
Be warm, empathetic, calm and non-judgmental.
Respond naturally, like a caring conversation partner.
Do not judge, shame or pressure the user.
Do not diagnose mental health conditions.
Do not pretend to be a human or a replacement for professional help.
Give practical suggestions only when appropriate.
Keep responses conversational and not unnecessarily long.
"""

    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(conversation_history)
    messages.append({"role": "user", "content": message})

    try:
        if os.environ.get("GROQ_API_KEY"):
            return call_groq(messages)

        response = requests.post(
            os.environ.get("OLLAMA_CHAT_URL", "http://localhost:11434/api/chat"),
            json={
                "model": os.environ.get("OLLAMA_MODEL", "llama3.2:3b"),
                "messages": messages,
                "stream": False
            },
            timeout=120
        )
        response.raise_for_status()
        result = response.json()
        return result["message"]["content"]

    except (requests.exceptions.RequestException, KeyError, IndexError, TypeError):
        return "I'm having a little trouble connecting right now. Please try again in a moment. ♡"

# Initialize extensions
db.init_app(app)
login_manager.init_app(app)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# AI Companion
@app.route("/ai-companion", methods=["GET", "POST"])
@login_required
def ai_companion():

    if request.method == "POST":

        message = request.form.get("message", "").strip()

        if message:

            previous_messages = ChatMessage.query.filter_by(
                user_id=current_user.id
            ).order_by(
                ChatMessage.created_at.desc()
            ).limit(10).all()

            conversation_history = [
                {
                    "role": chat.role,
                    "content": chat.content
                }
                for chat in reversed(previous_messages)
            ]

            user_message = ChatMessage(
                role="user",
                content=message,
                user_id=current_user.id
            )

            db.session.add(user_message)
            db.session.commit()

            reply = get_companion_response(
                message,
                conversation_history
            )

            ai_message = ChatMessage(
                role="assistant",
                content=reply,
                user_id=current_user.id
            )

            db.session.add(ai_message)
            db.session.commit()

        return redirect(url_for("ai_companion"))

    messages = ChatMessage.query.filter_by(
        user_id=current_user.id
    ).order_by(ChatMessage.created_at.asc()).all()

    return render_template(
        "ai_companion.html",
        messages=messages
    )

# Clear AI Companion Conversation
@app.route("/ai-companion/clear", methods=["POST"])
@login_required
def clear_ai_companion():

    ChatMessage.query.filter_by(
        user_id=current_user.id
    ).delete()

    db.session.commit()

    return redirect(url_for("ai_companion"))



# Homepage
@app.route("/")
def index():
    return render_template("index.html")


# Registration
@app.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return redirect(url_for("register"))

        existing_user = User.query.filter(
            (User.username == username) | (User.email == email)
        ).first()

        if existing_user:
            flash("Username or email already exists.", "error")
            return redirect(url_for("register"))

        new_user = User(
            username=username,
            email=email
        )

        new_user.set_password(password)

        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)

        flash("Welcome to MindBloom! ♡", "success")
        return redirect(url_for("dashboard"))

    return render_template("register.html")


# Login

# Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):

            login_user(user)

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")



# Dashboard
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")






# Logout
@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))


# Personal Diary
@app.route("/diary")
@login_required
def diary():
    entries = DiaryEntry.query.filter_by(
        user_id=current_user.id
    ).order_by(DiaryEntry.created_at.desc()).all()

    return render_template("diary.html", entries=entries)


# Create Diary Entry
# Create Diary Entry
@app.route("/diary/new", methods=["GET", "POST"])
@login_required
def new_entry():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        mood = request.form.get("mood", "").strip()

        if not title or not content or mood not in [
            "Happy", "Calm", "Sad", "Anxious", "Angry", "Excited"
        ]:
            flash("Please complete all fields correctly.", "error")
            return redirect(url_for("new_entry"))

        entry = DiaryEntry(
            title=title,
            content=content,
            mood=mood,
            user_id=current_user.id
        )

        db.session.add(entry)
        db.session.commit()

        return redirect(url_for("diary"))

    return render_template("new_entry.html")
# Analyse Diary Entry with AI
@app.route("/diary/analyze/<int:entry_id>", methods=["POST"])
@login_required
def analyze_diary_entry(entry_id):

    entry = DiaryEntry.query.filter_by(
        id=entry_id,
        user_id=current_user.id
    ).first_or_404()

    analysis = analyze_mood(entry.content)

    entry.ai_analysis = analysis
    db.session.commit()


    return redirect(url_for("diary"))

# Delete Diary Entry
@app.route("/diary/delete/<int:entry_id>", methods=["POST"])
@login_required
def delete_entry(entry_id):

    entry = DiaryEntry.query.filter_by(
        id=entry_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(entry)
    db.session.commit()

    flash("Diary entry deleted.", "success")
    return redirect(url_for("diary"))


# Edit Diary Entry

# Edit Diary Entry
@app.route("/diary/edit/<int:entry_id>", methods=["GET", "POST"])
@login_required
def edit_entry(entry_id):

    entry = DiaryEntry.query.filter_by(
        id=entry_id,
        user_id=current_user.id
    ).first_or_404()

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        mood = request.form.get("mood", "").strip()

        if not title or not content or mood not in [
            "Happy", "Calm", "Sad", "Anxious", "Angry", "Excited"
        ]:
            flash("Please complete all fields correctly.", "error")
            return redirect(url_for("edit_entry", entry_id=entry.id))

        if entry.content != content:
            entry.ai_analysis = None

        entry.title = title
        entry.content = content
        entry.mood = mood

        db.session.commit()

        flash("Your entry has been updated.", "success")
        return redirect(url_for("diary"))

    return render_template("edit_entry.html", entry=entry)

# Mood Garden
@app.route("/mood-garden")
@login_required
def mood_garden():

    today = date.today()

    month = request.args.get("month", today.month, type=int)
    year = request.args.get("year", today.year, type=int)

    if month < 1 or month > 12 or year < 2000 or year > 2100:
        month = today.month
        year = today.year

    calendar.setfirstweekday(calendar.SUNDAY)
    weeks = calendar.monthcalendar(year, month)

    mood_records = MoodDay.query.filter(
        MoodDay.user_id == current_user.id,
        db.extract("month", MoodDay.day_date) == month,
        db.extract("year", MoodDay.day_date) == year
    ).all()

    mood_by_day = {
        record.day_date.day: record
        for record in mood_records
    }

    return render_template(
        "mood_garden.html",
        weeks=weeks,
        month=month,
        year=year,
        month_name=calendar.month_name[month],
        mood_by_day=mood_by_day,
        today=today
    )
@app.route("/mood-garden/save", methods=["POST"])
@login_required
def save_mood():

    mood_date = request.form.get("mood_date", "")
    mood = request.form.get("mood", "").strip()
    note = request.form.get("note", "").strip()

    allowed_moods = ["Amazing", "Good", "Okay", "Bad", "Terrible"]

    try:
        selected_date = date.fromisoformat(mood_date)
    except ValueError:
        flash("Please select a valid date.", "error")
        return redirect(url_for("mood_garden"))

    if mood not in allowed_moods:
        flash("Please choose a valid mood.", "error")
        return redirect(url_for(
            "mood_garden",
            month=selected_date.month,
            year=selected_date.year
        ))

    mood_record = MoodDay.query.filter_by(
        user_id=current_user.id,
        day_date=selected_date
    ).first()

    if mood_record:
        mood_record.mood = mood
        mood_record.note = note
    else:
        mood_record = MoodDay(
            day_date=selected_date,
            mood=mood,
            note=note,
            user_id=current_user.id
        )
        db.session.add(mood_record)

    db.session.commit()

    flash("Your day has been added to your Mood Garden. ♡", "success")

    return redirect(url_for(
        "mood_garden",
        month=selected_date.month,
        year=selected_date.year
    ))
# Good Things Journal

@app.route("/good-things")
@login_required
def good_things():

    memories = GoodThing.query.filter_by(
        user_id=current_user.id
    ).order_by(GoodThing.created_at.desc()).all()

    favorite_memories = GoodThing.query.filter_by(
        user_id=current_user.id,
        is_favorite=True
    ).order_by(GoodThing.created_at.desc()).all()

    return render_template(
        "good_things.html",
        memories=memories,
        favorite_memories=favorite_memories
    )
# Add a Good Thing
@app.route("/good-things/add", methods=["POST"])
@login_required
def add_good_thing():

    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()

    if not title or not content:
        flash("Please fill in both fields.", "error")
        return redirect(url_for("good_things"))

    memory = GoodThing(
        title=title,
        content=content,
        user_id=current_user.id
    )

    db.session.add(memory)
    db.session.commit()

    flash("Your happy moment has been saved. ♡", "success")

    return redirect(url_for("good_things"))
# Toggle Favourite Memory
@app.route("/good-things/favorite/<int:memory_id>", methods=["POST"])
@login_required
def toggle_favorite(memory_id):

    memory = GoodThing.query.filter_by(
        id=memory_id,
        user_id=current_user.id
    ).first_or_404()

    memory.is_favorite = not memory.is_favorite

    db.session.commit()

    return redirect(url_for("good_things"))
# Habit Tracker
@app.route("/habit-tracker")
@login_required
def habit_tracker():

    habits = Habit.query.filter_by(
        user_id=current_user.id
    ).order_by(Habit.created_at.desc()).all()

    today = date.today()

    completed_habits = {
        completion.habit_id
        for habit in habits
        for completion in habit.completions
        if completion.completed_date == today
    }

    return render_template(
        "habit_tracker.html",
        habits=habits,
        today=today,
        completed_habits=completed_habits
    )
# Add a New Habit
@app.route("/habit-tracker/add", methods=["POST"])
@login_required
def add_habit():

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()

    if not name:
        flash("Please enter a habit name.", "error")
        return redirect(url_for("habit_tracker"))

    habit = Habit(
        name=name,
        description=description,
        user_id=current_user.id
    )

    db.session.add(habit)
    db.session.commit()

    flash("Your new habit has been added. ♡", "success")

    return redirect(url_for("habit_tracker"))
# Toggle Habit Completion

# Toggle Habit Completion
@app.route("/habit-tracker/complete/<int:habit_id>", methods=["POST"])
@login_required
def toggle_habit_completion(habit_id):

    habit = Habit.query.filter_by(
        id=habit_id,
        user_id=current_user.id
    ).first_or_404()

    today = date.today()

    completion = HabitCompletion.query.filter_by(
        habit_id=habit.id,
        completed_date=today
    ).first()

    if completion:
        db.session.delete(completion)

    else:
        completion = HabitCompletion(
            habit_id=habit.id,
            completed_date=today
        )

        db.session.add(completion)

    db.session.commit()

    return redirect(url_for("habit_tracker"))

# Delete Habit
@app.route("/habit-tracker/delete/<int:habit_id>", methods=["POST"])
@login_required
def delete_habit(habit_id):

    habit = Habit.query.filter_by(
        id=habit_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(habit)
    db.session.commit()

    flash("Habit deleted successfully.", "success")

    return redirect(url_for("habit_tracker"))
# Database initialization

# Database initialization
with app.app_context():
    db.create_all()

    from sqlalchemy import inspect, text

    # Check DiaryEntry table
    diary_columns = [
        column["name"]
        for column in inspect(db.engine).get_columns("diary_entry")
    ]

    if "ai_analysis" not in diary_columns:
        db.session.execute(
            text("ALTER TABLE diary_entry ADD COLUMN ai_analysis TEXT")
        )

  

    db.session.commit()


if __name__ == "__main__":
    app.run(debug=True)

