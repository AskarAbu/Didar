/**
 * FaceID System - Full Version with Eye Blink Check
 */

const LIVENESS_STEPS = [
    { id: 'center', text: '1. Камераға тік қараңыз', color: '#007bff' },
    { id: 'blink', text: '2. Көзіңізді жұмып-ашыңыз', color: '#ffc107' },
    { id: 'right', text: '3. Басыңызды ОҢҒА бұрыңыз', color: '#28a745' },
    { id: 'left', text: '4. Басыңызды СОЛҒА бұрыңыз', color: '#28a745' },
    { id: 'close', text: '5. Камераға ЖАҚЫНДАҢЫЗ', color: '#dc3545' }
];

let faceStream = null;
let blinkFrames = [];

async function startRegistrationProcess() {
    const name = document.getElementById('name')?.value.trim();
    const sClass = document.getElementById('class')?.value.trim();

    if (!name || !sClass) {
        alert("Аты-жөніңізді және сыныбыңызды жазыңыз!");
        return;
    }

    document.getElementById('form-box').style.display = 'none';
    document.getElementById('camera-wrapper').style.display = 'block';

    initFaceID('register');
}

async function initFaceID(actionType) {
    const video = document.getElementById('video');
    const statusLabel = document.getElementById('status-label');

    try {
        faceStream = await navigator.mediaDevices.getUserMedia({ 
            video: { width: 640, height: 480 } 
        });
        video.srcObject = faceStream;

        if (actionType === 'register') {
            runLivenessStep(0, video, statusLabel, (finalImg) => {
                sendData(finalImg, blinkFrames, 'register');
            });
        } else {
            statusLabel.innerText = "Тану процесі...";
            await new Promise(r => setTimeout(r, 2000));
            const img = captureFrame(video);
            sendData(img, [], 'verify');
        }
    } catch (err) {
        statusLabel.innerText = "Камера қатесі!";
    }
}

function captureFrame(video) {
    const canvas = document.createElement('canvas');
    canvas.width = 400;
    canvas.height = 300;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, 400, 300);
    return canvas.toDataURL('image/jpeg', 0.5);
}

async function runLivenessStep(index, video, label, onComplete) {
    if (index >= LIVENESS_STEPS.length) {
        label.innerText = "Аяқталды!";
        const finalImg = captureFrame(video);
        onComplete(finalImg);
        return;
    }

    const step = LIVENESS_STEPS[index];
    label.innerText = step.text;
    label.style.color = step.color;

    if (step.id === 'blink') {
        blinkFrames = [];
        let interval = setInterval(() => {
            blinkFrames.push(captureFrame(video));
        }, 200);
        await new Promise(r => setTimeout(r, 2200));
        clearInterval(interval);
    } else {
        await new Promise(r => setTimeout(r, 2000));
    }

    runLivenessStep(index + 1, video, label, onComplete);
}

async function sendData(img, blinks, action) {
    const endpoint = action === 'register' ? '/register_action' : '/verify';

    try {
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                final_img: img,
                blink_frames: blinks,
                name: document.getElementById('name')?.value || null,
                class: document.getElementById('class')?.value || null
            })
        });

        const result = await response.json();

        if (faceStream) {
            faceStream.getTracks().forEach(track => track.stop());
        }

        if (result.status === 'success') {

            // FIX 1: сохраняем пользователя
            if (action === 'verify') {
                sessionStorage.setItem('voter_name', result.name);
                sessionStorage.setItem('voter_class', result.class);
            }

            // FIX 2: убираем alert (он мешает UX)
            // alert(action === 'register' ? "Тіркелу сәтті!" : `Қош келдіңіз, ${result.name}!`);

            // FIX 3: НЕ трогаем register
            if (action === 'register') {
                alert("Тіркелу сәтті!");
                window.location.href = '/';
                return;
            }

            // FIX 4: при verify НЕ перезагружаем и НЕ ломаем страницу
            if (action === 'verify') {
                // если есть обработчик (vote.html) — вызываем
                if (typeof window.onFaceSuccess === "function") {
                    window.onFaceSuccess(result);
                }
            }

        } else {
            alert(result.msg || "Қате");
            // ❌ УДАЛЕНО location.reload();
        }

    } catch (e) {
        alert("Байланыс қатесі!");
        // ❌ УДАЛЕНО location.reload();
    }
}