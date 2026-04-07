import os, cv2, numpy as np, pandas as pd, face_recognition, base64, math
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from datetime import datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'it_school_3_ultra_secure_voting_system_2026_full_v4'
CANDIDATES_FILE = "candidates.xlsx"
UPLOAD_FOLDER = "static/candidates"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ПАРОЛЬ АДМИНА
ADMIN_PASSWORD = "Kgkua123@"

# --- ИНИЦИАЛИЗАЦИЯ БАЗЫ ---
def init_db():
    files = {
        'students.xlsx': ['Name', 'Class', 'Encoding'],
        'votes.xlsx': ['Name', 'Candidate', 'Time', 'Class'],
        'candidates.xlsx': ['ID', 'Name', 'Slogan', 'Photo']
    }
    for file, cols in files.items():
        if not os.path.exists(file):
            pd.DataFrame(columns=cols).to_excel(file, index=False)

init_db()

# --- ФУНКЦИЯ ПРОВЕРКИ ГЛАЗ (EAR) ---
def calculate_ear(eye):
    # Расстояния между вертикальными точками века
    A = math.dist(eye[1], eye[5])
    B = math.dist(eye[2], eye[4])
    # Расстояние между уголками глаза (горизонталь)
    C = math.dist(eye[0], eye[3])
    # Вычисление коэффициента
    ear = (A + B) / (2.0 * C)
    return ear

def decode_base64_image(base64_string):
    if not base64_string or ',' not in base64_string: return None
    try:
        img_data = base64.b64decode(base64_string.split(',')[1])
        nparr = np.frombuffer(img_data, np.uint8)
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    except: return None

# --- МАРШРУТЫ ---
@app.route('/')
def index(): return render_template('index.html')

@app.route('/register')
def register_page(): return render_template('register.html')

@app.route('/vote')
def vote_page():
    try:
        df = pd.read_excel('candidates.xlsx')
        candidates = df.to_dict('records')
    except: candidates = []
    return render_template('vote.html', candidates=candidates)
# --- Страница входа для админа ---
# Логин админа
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login_page():  # <-- переименовали функцию
    if request.method == 'POST':
        if request.form.get('password') == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_panel'))
        return render_template('login.html', error="Құпия сөз қате!")
    return render_template('login.html')


# --- Логин админа ---
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        if request.form.get('password') == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_panel'))
        return render_template('login.html', error="Құпия сөз қате!")
    return render_template('login.html')


# --- Панель админа ---
@app.route('/admin', methods=['GET'])
def admin_panel():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    # Загрузка кандидатов
    if os.path.exists(CANDIDATES_FILE):
        df = pd.read_excel(CANDIDATES_FILE)
        candidates = df.to_dict('records')
    else:
        candidates = []

    return render_template('admin.html', candidates=candidates)


# --- Добавление кандидата ---
@app.route('/add_candidate', methods=['POST'])
def add_candidate():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    name = request.form.get('name')
    slogan = request.form.get('slogan', '')
    photo_file = request.files.get('photo')
    photo_path = ''

    if photo_file and photo_file.filename != '':
        filename = secure_filename(photo_file.filename)
        photo_path = os.path.join(UPLOAD_FOLDER, filename)
        photo_file.save(photo_path)
        photo_path = '/' + photo_path.replace("\\", "/")  # для HTML

    # Чтение существующего файла или создание нового
    if os.path.exists(CANDIDATES_FILE):
        df = pd.read_excel(CANDIDATES_FILE)
    else:
        df = pd.DataFrame(columns=['ID', 'Name', 'Slogan', 'Photo'])

    new_id = (df['ID'].max() + 1) if not df.empty else 1
    df = pd.concat([df, pd.DataFrame([{
        'ID': new_id,
        'Name': name,
        'Slogan': slogan,
        'Photo': photo_path
    }])], ignore_index=True)

    df.to_excel(CANDIDATES_FILE, index=False)
    return redirect(url_for('admin_panel'))


# --- Удаление кандидата ---
@app.route('/delete_candidate/<int:candidate_id>', methods=['GET'])
def delete_candidate(candidate_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    if os.path.exists(CANDIDATES_FILE):
        df = pd.read_excel(CANDIDATES_FILE)
        df = df[df['ID'] != candidate_id]
        df.to_excel(CANDIDATES_FILE, index=False)

    return redirect(url_for('admin_panel'))


# --- Выход ---
@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))



# --- РЕГИСТРАЦИЯ С ПРОВЕРКОЙ МОРГАНИЯ ---
@app.route('/register_action', methods=['POST'])
def register_action():
    try:
        data = request.json
        name, s_class = data.get('name', '').strip(), data.get('class', '').strip()
        img = decode_base64_image(data.get('final_img'))
        blink_frames = data.get('blink_frames', []) # Список кадров для анализа моргания

        if not name or not s_class or img is None:
            return jsonify({'status': 'error', 'msg': 'Мәліметтер толық емес!'})

        # 1. АНАЛИЗ МОРГАНИЯ (LIVENESS)
        blink_detected = False
        if blink_frames:
            for frame_b64 in blink_frames:
                b_img = decode_base64_image(frame_b64)
                if b_img is None: continue
                
                rgb_b = cv2.cvtColor(b_img, cv2.COLOR_BGR2RGB)
                landmarks = face_recognition.face_landmarks(rgb_b)
                
                if landmarks:
                    for face in landmarks:
                        left_ear = calculate_ear(face['left_eye'])
                        right_ear = calculate_ear(face['right_eye'])
                        avg_ear = (left_ear + right_ear) / 2.0
                        
                        # Если нашли хоть один кадр с закрытыми глазами (< 0.20)
                        if avg_ear < 0.20:
                            blink_detected = True
                            break
                if blink_detected: break
        
        if not blink_detected:
            return jsonify({'status': 'error', 'msg': 'Алаяқтыққа күдік! Көзді жұму анықталмады. Фото қолдануға болмайды.'})

        # 2. СОХРАНЕНИЕ ПОЛЬЗОВАТЕЛЯ
        small_img = cv2.resize(img, (0, 0), fx=0.25, fy=0.25)
        rgb_img = cv2.cvtColor(small_img, cv2.COLOR_BGR2RGB)
        encodings = face_recognition.face_encodings(rgb_img)
        
        if not encodings:
            return jsonify({'status': 'error', 'msg': 'Бет анықталмады.'})

        df = pd.read_excel('students.xlsx')
        if not df.empty and name in df['Name'].values:
            return jsonify({'status': 'error', 'msg': 'Бұл есім тіркелген!'})
            
        new_row = pd.DataFrame([{'Name': name, 'Class': s_class, 'Encoding': ','.join(map(str, encodings[0]))}])
        pd.concat([df, new_row], ignore_index=True).to_excel('students.xlsx', index=False)
        return jsonify({'status': 'success'})
        
    except Exception as e:
        return jsonify({'status': 'error', 'msg': f'Сервер қатесі: {str(e)}'})

@app.route('/verify', methods=['POST'])
def verify():
    try:
        data = request.json
        img = decode_base64_image(data.get('final_img'))
        if img is None: return jsonify({'status': 'error', 'msg': 'Сурет алынбады'})

        small_img = cv2.resize(img, (0, 0), fx=0.25, fy=0.25)
        rgb_img = cv2.cvtColor(small_img, cv2.COLOR_BGR2RGB)
        unknown_enc = face_recognition.face_encodings(rgb_img, model="small")
        
        if not unknown_enc: return jsonify({'status': 'unknown', 'msg': 'Бет табылмады.'})

        df = pd.read_excel('students.xlsx')
        if df.empty: return jsonify({'status': 'empty', 'msg': 'База бос!'})
        
        known_encs = [np.array(list(map(float, x.split(',')))) for x in df['Encoding']]
        matches = face_recognition.compare_faces(known_encs, unknown_enc[0], tolerance=0.5)
        
        if True in matches:
            idx = matches.index(True)
            name, s_class = df.iloc[idx]['Name'], df.iloc[idx]['Class']
            
            v_df = pd.read_excel('votes.xlsx')
            if not v_df.empty and name in v_df['Name'].values:
                return jsonify({'status': 'already_voted', 'msg': 'Сіз дауыс беріп қойғансыз!'})
                
            return jsonify({'status': 'success', 'name': name, 'class': s_class})
        return jsonify({'status': 'unknown', 'msg': 'Танылмады.'})
    except: return jsonify({'status': 'error'})

@app.route('/cast_vote', methods=['POST'])
def cast_vote():
    try:
        data = request.json
        df = pd.read_excel('votes.xlsx')
        new_v = pd.DataFrame([{
            'Name': data['name'], 'Candidate': data['candidate'], 
            'Class': data['class'], 'Time': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }])
        pd.concat([df, new_v], ignore_index=True).to_excel('votes.xlsx', index=False)
        return jsonify({'status': 'ok'})
    except: return jsonify({'status': 'error'})

@app.route('/live')
def live():
    try:
        df = pd.read_excel('votes.xlsx')
        votes = df.to_dict('records')
    except:
        votes = []
    return render_template('live.html', votes=votes)
@app.route('/get_stats')
def get_stats():
    try:
        # Голоса
        votes_df = pd.read_excel('votes.xlsx')
        total_votes = len(votes_df)

        # Ученики
        students_df = pd.read_excel('students.xlsx')
        total_reg = len(students_df)

        # Результаты по кандидатам
        results = {}
        if not votes_df.empty:
            results = votes_df['Candidate'].value_counts().to_dict()

        # Последние 10 голосов
        logs = []
        if not votes_df.empty:
            logs = votes_df.tail(10).iloc[::-1].to_dict('records')

        return jsonify({
            "total_votes": total_votes,
            "total_reg": total_reg,
            "results": results,
            "logs": logs
        })

    except Exception as e:
        return jsonify({
            "total_votes": 0,
            "total_reg": 0,
            "results": {},
            "logs": []
        })

    
    

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000, threaded=True)
