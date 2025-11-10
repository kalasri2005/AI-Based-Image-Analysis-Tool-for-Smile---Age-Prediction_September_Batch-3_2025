const authDiv = document.getElementById('auth');
const appDiv = document.getElementById('app');
const video = document.getElementById('video');
const canvas = document.getElementById('canvas');
const ctx = canvas.getContext('2d');
const resultsDiv = document.getElementById('results');
const selfieImg = document.getElementById('selfie');
const captureBtn = document.getElementById('capture');
const logoutBtn = document.getElementById('logout');

// Check authentication on load
fetch('http://localhost:5000/check_auth', {
    credentials: 'include'
})
    .then(response => response.json())
    .then(data => {
        if (data.authenticated) {
            showApp();
        } else {
            showAuth();
        }
    })
    .catch(err => {
        console.error('Error checking auth:', err);
        showAuth();
    });

function showAuth() {
    authDiv.style.display = 'block';
    appDiv.style.display = 'none';
}

function showApp() {
    authDiv.style.display = 'none';
    appDiv.style.display = 'block';
    initVideo();
}

// Access webcam
function initVideo() {
    navigator.mediaDevices.getUserMedia({ video: true })
        .then(stream => {
            video.srcObject = stream;
        })
        .catch(err => {
            console.error('Error accessing webcam:', err);
            resultsDiv.innerHTML = 'Error accessing webcam.';
        });
}

// Logout
logoutBtn.addEventListener('click', () => {
    fetch('http://localhost:5000/logout', {
        credentials: 'include'
    })
        .then(response => response.json())
        .then(data => {
            showAuth();
        })
        .catch(err => {
            console.error('Error logging out:', err);
        });
});

// Capture frame and send to backend
captureBtn.addEventListener('click', () => {
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    ctx.drawImage(video, 0, 0);
    canvas.toBlob(blob => {
        const formData = new FormData();
        formData.append('image', blob, 'frame.jpg');

        fetch('http://localhost:5000/predict', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                resultsDiv.innerHTML = `Error: ${data.error}`;
            } else {
                resultsDiv.innerHTML = `Smile: ${data.smile}<br>Age: ${data.age}`;
                if (data.smile === 'Smiling') {
                    // Auto-save selfie
                    const link = document.createElement('a');
                    link.download = 'selfie.jpg';
                    link.href = canvas.toDataURL();
                    link.click();
                    selfieImg.src = canvas.toDataURL();
                    selfieImg.style.display = 'block';
                } else {
                    selfieImg.style.display = 'none';
                }
            }
        })
        .catch(err => {
            console.error('Error:', err);
            resultsDiv.innerHTML = 'Error processing image.';
        });
    });
});

// Optional: Auto-capture every 5 seconds
setInterval(() => {
    if (video.srcObject && appDiv.style.display !== 'none') {
        captureBtn.click();
    }
}, 5000);
