from flask import Flask, render_template, request, redirect, url_for, session

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Replace with a secure key
app.config['SESSION_PERMANENT'] = False  # sessions expire when browser closes
USERS = {'student': 'password123'}  # Demo user
USER_SCHEDULES = {}  # Stores schedules per user
USER_TASKS = {}  # Stores tasks per user
USER_SESSIONS = {}  # Stores study sessions per user
USER_REMINDERS = {}  # Stores reminders per user

from datetime import datetime

# helper to parse HTML datetime-local value

def parse_datetime_local(val):
    try:
        return datetime.strptime(val, "%Y-%m-%dT%H:%M")
    except Exception:
        return None

@app.route('/account')
def account():
    if 'user' not in session:
        return redirect(url_for('login'))
    username = session['user']
    schedule = USER_SCHEDULES.get(username)
    sessions = USER_SESSIONS.get(username, [])
    reminders = USER_REMINDERS.get(username, [])
    return render_template('account.html', username=username, schedule=schedule,
                           sessions=sessions, reminders=reminders)

@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    success = None
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if not username or not password:
            error = 'Username and password are required.'
        elif username in USERS:
            error = 'Username already exists.'
        else:
            USERS[username] = password
            session['user'] = username
            return redirect(url_for('home'))
    return render_template('register.html', error=error, success=success)

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username in USERS and USERS[username] == password:
            session['user'] = username
            return redirect(url_for('home'))
        else:
            error = 'Invalid username or password.'
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username in USERS and USERS[username] == password:
            session['user'] = username
            session.permanent = False  # session expires when browser is closed
            return redirect(url_for('home'))
        else:
            error = 'Invalid username or password.'
            return render_template('login.html', error=error)
    else:
        if 'user' not in session:
            return render_template('login.html', error=None)
        user = session.get('user')
        return render_template('index.html', user=user)

@app.route('/schedule', methods=['GET', 'POST'])
def schedule():
    if 'user' not in session:
        return redirect(url_for('login'))
    username = session['user']
    schedule = USER_SCHEDULES.get(username)
    subjects_val = ''
    hours_val = '1'
    goal_val = ''
    warning = None
    if request.method == 'POST':
        subjects = request.form.get('subjects', '')
        hours = request.form.get('hours', '1')
        goal = request.form.get('goal', '')
        subjects_val = subjects
        hours_val = hours
        goal_val = goal
        subject_periods = []
        for s in subjects.split(','):
            s = s.strip()
            if ':' in s:
                name, period = s.split(':', 1)
                try:
                    period = int(period.strip())
                    subject_periods.append((name.strip(), period))
                except ValueError:
                    continue
            elif s:
                subject_periods.append((s, 1))  # Default period 1 if not specified
        hours = int(hours)
        schedule = []
        if subject_periods:
            total_periods = sum(period for _, period in subject_periods)
            if total_periods == 0:
                schedule = ["No valid periods entered."]
            else:
                for name, period in subject_periods:
                    allocated = hours * period / total_periods
                    hr = int(allocated)
                    min = int(round((allocated - hr) * 60))
                    time_str = f"{hr} hr" if hr else ""
                    if min:
                        time_str += f" {min} min"
                    if not time_str:
                        time_str = "0 min"
                    schedule.append(f"{name}: {time_str} per day (Periods: {period})")
        else:
            schedule = ["No subjects entered."]
        USER_SCHEDULES[username] = schedule
    return render_template('schedule.html', schedule=schedule, warning=warning, subjects_val=subjects_val, hours_val=hours_val, goal_val=goal_val)

@app.route('/tasks', methods=['GET', 'POST'])
def tasks():
    if 'user' not in session:
        return redirect(url_for('login'))
    username = session['user']
    tasks = USER_TASKS.get(username, [])
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        desc = request.form.get('desc', '').strip()
        deadline = request.form.get('deadline', '').strip()
        if title and deadline:
            task = {'title': title, 'desc': desc, 'deadline': deadline}
            USER_TASKS.setdefault(username, []).append(task)
            tasks = USER_TASKS[username]
    return render_template('tasks.html', tasks=tasks)

@app.route('/productivity', methods=['GET', 'POST'])
def productivity():
    if 'user' not in session:
        return redirect(url_for('login'))
    username = session['user']
    sessions = USER_SESSIONS.get(username, [])

    # determine if there's an active (ongoing) session
    active = None
    for sess in reversed(sessions):
        if sess.get('end') is None:
            active = sess
            break

    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'start':
            subject = request.form.get('subject', '').strip() or 'General'
            new_sess = {
                'subject': subject,
                'start': datetime.now(),
                'end': None,
                'duration': None,
            }
            sessions.append(new_sess)
            USER_SESSIONS[username] = sessions
            active = new_sess
        elif action == 'stop' and active:
            active['end'] = datetime.now()
            delta = active['end'] - active['start']
            active['duration'] = delta.total_seconds() / 3600.0
            active = None

    return render_template('productivity.html', sessions=sessions, active=active)

@app.route('/reminders', methods=['GET', 'POST'])
def reminders():
    if 'user' not in session:
        return redirect(url_for('login'))
    username = session['user']
    reminders = USER_REMINDERS.get(username, [])

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        dt_str = request.form.get('datetime', '').strip()
        when = parse_datetime_local(dt_str)
        if title and when:
            rem = {'title': title, 'time': when}
            reminders.append(rem)
            # keep sorted by time
            reminders.sort(key=lambda r: r['time'])
            USER_REMINDERS[username] = reminders

    return render_template('reminders.html', reminders=reminders)

@app.route('/analytics')
def analytics():
    if 'user' not in session:
        return redirect(url_for('login'))
    username = session['user']
    sessions = USER_SESSIONS.get(username, [])
    tasks = USER_TASKS.get(username, [])
    reminders = USER_REMINDERS.get(username, [])

    total_hours = sum((s.get('duration') or 0) for s in sessions)
    session_count = len(sessions)
    task_count = len(tasks)
    upcoming = [r for r in reminders if r['time'] >= datetime.now()]

    # compute breakdown by subject for pie chart
    subject_hours = {}
    for s in sessions:
        subj = s.get('subject', 'General')
        hrs = s.get('duration') or 0
        if hrs > 0:
            subject_hours[subj] = subject_hours.get(subj, 0) + hrs
    # if every subject had zero hours, drop the dict to indicate no chart
    if not subject_hours:
        subject_hours = None

    return render_template('analytics.html', total_hours=total_hours,
                           session_count=session_count,
                           task_count=task_count,
                           upcoming=upcoming,
                           subject_hours=subject_hours)

if __name__ == '__main__':
    app.run(debug=True)