from flask import Flask, render_template, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from sumy.parsers.plaintext import PlaintextParser
from sumy.nlp.tokenizers import Tokenizer
from sumy.summarizers.lsa import LsaSummarizer
from sumy.nlp.stemmers import Stemmer
from sumy.utils import get_stop_words
from datetime import datetime
from babel.dates import format_datetime

app = Flask(__name__)
app.secret_key = "secretkey"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
db = SQLAlchemy(app)

LANGUAGE = "arabic"

# ---------- قاعدة البيانات ----------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))
    summaries = db.relationship('Summary', backref='user', lazy=True)

class Summary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text)
    summary = db.Column(db.Text)
    date = db.Column(db.DateTime, default=datetime.now)
    level = db.Column(db.String(10))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))

with app.app_context():
    db.create_all()

# ---------- تحويل الأرقام إلى عربية ----------
def convert_to_arabic_numbers(text):
    return text.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))

# ---------- تصحيح أسماء الشهور ----------
def fix_arabic_months(text):
    months_map = {
        "يناير": "يناير",
        "فبراير": "فبراير",
        "مارس": "مارس",
        "أبريل": "أبريل",
        "مايو": "مايو",
        "يونيو": "يونيو",
        "يوليو": "يوليو",
        "أغسطس": "أغسطس",
        "سبتمبر": "سبتمبر",
        "أكتوبر": "أكتوبر",
        "نوفمبر": "نوفمبر",
        "ديسمب": "ديسمبر",
        "ديسمبر": "ديسمبر"
    }
    for wrong, correct in months_map.items():
        text = text.replace(wrong, correct)
    return text

# ---------- دالة التلخيص ----------
def summarize_text(text, level):
    parser = PlaintextParser.from_string(text, Tokenizer(LANGUAGE))
    stemmer = Stemmer(LANGUAGE)
    summarizer = LsaSummarizer(stemmer)
    summarizer.stop_words = get_stop_words(LANGUAGE)

    sentence_count = {"short": 2, "medium": 4, "long": 6}.get(level, 4)

    summary = summarizer(parser.document, sentence_count)
    return " ".join(str(sentence) for sentence in summary)

# ---------- الصفحات ----------
@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('index.html')

@app.route('/summarize', methods=['POST'])
def summarize():
    text = request.form['text']
    level = request.form['level']
    summary = summarize_text(text, level)

    new_summary = Summary(text=text, summary=summary, level=level, user_id=session['user_id'])
    db.session.add(new_summary)
    db.session.commit()

    return render_template('index.html', summary=summary)

@app.route('/history')
def history():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    summaries = Summary.query.filter_by(user_id=session['user_id']).order_by(Summary.date.desc()).all()

    arabic_levels = {
        "short": "قصير",
        "medium": "متوسط",
        "long": "طويل"
    }

    arabic_summaries = []
    for s in summaries:
        formatted_date = format_datetime(
            s.date,
            "d MMMM yyyy - h:mm a",
            locale="ar"
        )

        formatted_date = fix_arabic_months(formatted_date)

        # إصلاح AM/PM بدون لمس كلمات أخرى
        formatted_date = formatted_date.replace(" ص", " صباحًا")
        formatted_date = formatted_date.replace(" م", " مساءً")

        formatted_date = convert_to_arabic_numbers(formatted_date)

        arabic_summaries.append({
            "id": s.id,
            "text": s.text,
            "summary": s.summary,
            "date": formatted_date,
            "arabic_level": arabic_levels.get(s.level, s.level)
        })

    return render_template('history.html', summaries=arabic_summaries)

@app.route('/delete/<int:id>', methods=['POST'])
def delete_summary(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    summary = Summary.query.get_or_404(id)
    if summary.user_id == session['user_id']:
        db.session.delete(summary)
        db.session.commit()
    return redirect(url_for('history'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username, password=password).first()
        if user:
            session['user_id'] = user.id
            return redirect(url_for('home'))
        else:
            return render_template('login.html', error="❌ اسم المستخدم أو كلمة المرور غير صحيحة.")
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            return render_template('register.html', error="⚠️ الاسم موجود بالفعل!")
        user = User(username=username, password=password)
        db.session.add(user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000, debug=True)
