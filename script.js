class KalaMudra {
    constructor() {
        this.mudras = [];
        this.currentMudra = null;
        this.video = document.getElementById('video');
        this.canvas = document.getElementById('canvas');
        this.ctx = this.canvas.getContext('2d');
        this.hands = new Hands({ locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${file}` });
        this.camera = null;
        this.currentUser = null;
        this.lastEvaluationAt = 0;
        this.evaluationInFlight = false;
        this.latestFeedback = null;

        this.loginScreen = document.getElementById('loginScreen');
        this.dashboard = document.getElementById('dashboard');
        this.loginEmail = document.getElementById('loginEmail');
        this.loginPassword = document.getElementById('loginPassword');
        this.submitLogin = document.getElementById('submitLogin');
        this.loginMessage = document.getElementById('loginMessage');
        this.logoutBtn = document.getElementById('logoutBtn');
        this.accountWelcome = document.getElementById('accountWelcome');
        this.accountInfo = document.getElementById('accountInfo');
        this.feedbackSummary = document.getElementById('feedbackSummary');
        this.feedbackList = document.getElementById('feedbackList');
        this.practiceFeedback = document.getElementById('practiceFeedback');

        this.init();
    }

    async init() {
        await Promise.all([this.loadMudras(), this.loadSession()]);
        this.bindEvents();
        this.setupHands();
        this.renderMudraHistory();
        this.renderAccount();
        this.renderFeedback();

        if (this.currentUser) {
            this.showDashboard();
            this.switchPage('login');
        } else {
            this.showLoginScreen();
        }
    }

    async loadMudras() {
        const response = await fetch('/api/mudras');
        this.mudras = await response.json();
    }

    async loadSession() {
        try {
            const response = await fetch('/api/me');
            if (!response.ok) {
                this.currentUser = null;
                return;
            }
            const data = await response.json();
            this.currentUser = {
                username: data.username,
                displayName: data.displayName,
                summary: data.summary,
                progress: data.progress,
                feedback: data.feedback
            };
            this.latestFeedback = data.feedback?.[0] || null;
        } catch {
            this.currentUser = null;
        }
    }

    bindEvents() {
        this.submitLogin.addEventListener('click', () => this.handleLogin());
        this.logoutBtn.addEventListener('click', () => this.handleLogout());

        [this.loginEmail, this.loginPassword].forEach(input => {
            input.addEventListener('keydown', (e) => {
                if (e.key === 'Enter') {
                    this.handleLogin();
                }
            });
        });

        document.querySelectorAll('.nav-btn').forEach(btn => {
            btn.addEventListener('click', (e) => this.switchPage(e.currentTarget.dataset.target));
        });

        document.getElementById('searchInput').addEventListener('input', (e) => this.renderMudraHistory(e.target.value));

        document.getElementById('mudraModal').querySelector('.close').addEventListener('click', () => {
            document.getElementById('mudraModal').style.display = 'none';
        });

        document.getElementById('practiceFromModal').addEventListener('click', () => {
            if (!this.currentMudra) {
                return;
            }
            this.selectMudraForPractice(this.currentMudra);
            document.getElementById('mudraModal').style.display = 'none';
            this.switchPage('practice');
        });

        document.getElementById('startPractice').addEventListener('click', async () => {
            if (!this.currentMudra) {
                alert('Please choose a mudra first.');
                return;
            }
            if (!this.currentUser) {
                alert('Please sign in first.');
                this.showLoginScreen();
                return;
            }
            await this.startCamera();
            document.getElementById('startPractice').style.display = 'none';
            document.getElementById('retryBtn').style.display = 'inline-block';
        });

        document.getElementById('retryBtn').addEventListener('click', () => {
            this.practiceFeedback.textContent = '';
            document.getElementById('result').innerHTML = '';
            if (this.camera) this.camera.start();
        });
    }

    async handleLogin() {
        const email = this.loginEmail.value.trim();
        const password = this.loginPassword.value;

        if (!email || !password) {
            this.loginMessage.textContent = 'Please enter both email and password.';
            return;
        }

        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
            this.loginMessage.textContent = 'Please enter a valid email address.';
            return;
        }

        if (!/^\d{6}$/.test(password)) {
            this.loginMessage.textContent = 'Password must be exactly 6 digits.';
            return;
        }

        try {
            const response = await fetch('/api/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password })
            });

            const data = await response.json();
            if (!response.ok) {
                this.loginMessage.textContent = data.error || 'Login failed.';
                return;
            }

            this.currentUser = {
                username: data.username,
                displayName: data.displayName,
                summary: data.summary
            };
            this.latestFeedback = null;
            this.loginMessage.textContent = '';
            await this.refreshDashboardData();
            this.showDashboard();
            this.switchPage('login');
        } catch {
            this.loginMessage.textContent = 'Unable to reach the server.';
        }
    }

    async handleLogout() {
        await fetch('/api/logout', { method: 'POST' });
        this.currentUser = null;
        this.latestFeedback = null;
        this.loginPassword.value = '';
        this.loginMessage.textContent = 'Signed out.';
        this.renderAccount();
        this.renderFeedback();
        this.showLoginScreen();
    }

    showLoginScreen() {
        this.loginScreen.classList.add('active');
        this.dashboard.classList.add('hidden');
        this.dashboard.classList.remove('active');
    }

    showDashboard() {
        this.loginScreen.classList.remove('active');
        this.dashboard.classList.remove('hidden');
        this.dashboard.classList.add('active');
    }

    switchPage(target) {
        if (!target) return;

        document.querySelectorAll('.nav-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.target === target);
        });

        document.querySelectorAll('#dashboard .page').forEach(page => {
            page.classList.toggle('active', page.id === target);
        });

        if (target === 'history') {
            this.renderMudraHistory(document.getElementById('searchInput').value);
        } else if (target === 'feedback') {
            this.renderFeedback();
        } else if (target === 'login') {
            this.renderAccount();
        }
    }

    async refreshDashboardData() {
        if (!this.currentUser) {
            return;
        }

        const response = await fetch('/api/progress');
        if (!response.ok) {
            return;
        }

        const data = await response.json();
        this.currentUser.summary = data.summary;
        this.currentUser.progress = data.progress;
        this.currentUser.feedback = data.feedback;
        this.latestFeedback = data.feedback?.[0] || this.latestFeedback;
        this.renderAccount();
        this.renderFeedback();
    }

    renderAccount() {
        if (!this.currentUser) {
            this.accountWelcome.textContent = 'Not signed in.';
            this.accountInfo.textContent = 'Use the login page to access your dashboard.';
            this.logoutBtn.style.display = 'none';
            return;
        }

        const summary = this.currentUser.summary || { attempts: 0, successes: 0, success_rate: 0 };
        this.accountWelcome.textContent = `Welcome, ${this.currentUser.displayName}.`;
        this.accountInfo.textContent = `Attempts: ${summary.attempts} | Successes: ${summary.successes} | Success rate: ${summary.success_rate}%`;
        this.logoutBtn.style.display = 'inline-block';
    }

    renderMudraHistory(filter = '') {
        const list = document.getElementById('mudraList');
        const query = filter.toLowerCase();
        list.innerHTML = this.mudras
            .filter(mudra => mudra.name.toLowerCase().includes(query))
            .map(mudra => `
                <div class="mudra-card" data-id="${mudra.id}">
                    <img src="${mudra.image}" alt="${mudra.name}" onerror="this.src='https://via.placeholder.com/300x200/8B0000/FFF8DC?text=${encodeURIComponent(mudra.name)}'">
                    <div class="mudra-card-body">
                        <h3>${mudra.name}</h3>
                        <p class="mudra-meaning">${mudra.meaning}</p>
                        <p class="mudra-history">${mudra.history}</p>
                    </div>
                </div>
            `).join('');

        document.querySelectorAll('.mudra-card').forEach(card => {
            card.addEventListener('click', () => this.showMudraDetails(card.dataset.id));
        });
    }

    showMudraDetails(id) {
        this.currentMudra = this.mudras.find(m => String(m.id) === String(id));
        if (!this.currentMudra) return;

        document.getElementById('modalImg').src = this.currentMudra.image;
        document.getElementById('modalName').textContent = this.currentMudra.name;
        document.getElementById('modalMeaning').textContent = this.currentMudra.meaning;
        document.getElementById('modalUsage').textContent = `Usage: ${this.currentMudra.usage}`;
        document.getElementById('modalHistory').textContent = `History: ${this.currentMudra.history}`;
        document.getElementById('mudraModal').style.display = 'block';
    }

    selectMudraForPractice(mudra) {
        this.currentMudra = mudra;
        document.getElementById('practiceTitle').textContent = `Practice: ${mudra.name}`;
        document.getElementById('startPractice').style.display = 'block';
        document.getElementById('retryBtn').style.display = 'none';
        this.practiceFeedback.textContent = '';
        document.getElementById('result').innerHTML = '';
        this.practiceFeedback.textContent = `Ready to practice ${mudra.name}.`;
    }

    async setupHands() {
        this.hands.setOptions({
            maxNumHands: 1,
            modelComplexity: 1,
            minDetectionConfidence: 0.7,
            minTrackingConfidence: 0.5
        });

        this.hands.onResults(this.onHandsResults.bind(this));
    }

    async startCamera() {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } });
            this.video.srcObject = stream;
            this.camera = new Camera(this.video, {
                onFrame: async () => {
                    await this.hands.send({ image: this.video });
                },
                width: 640,
                height: 480
            });
            this.camera.start();
        } catch {
            alert('Camera access denied. Please allow camera permission.');
        }
    }

    onHandsResults(results) {
        this.ctx.save();
        this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
        this.canvas.width = this.video.videoWidth;
        this.canvas.height = this.video.videoHeight;

        if (results.multiHandLandmarks && results.multiHandLandmarks.length > 0) {
            const landmarks = results.multiHandLandmarks[0];
            drawConnectors(this.ctx, landmarks, HAND_CONNECTIONS, { color: '#DAA520', lineWidth: 3 });
            drawLandmarks(this.ctx, landmarks, { color: '#FF9933', lineWidth: 2 });
            if (this.currentMudra && this.currentUser) {
                this.evaluateMudra(landmarks);
            }
        }

        this.ctx.restore();
    }

    async evaluateMudra(landmarks) {
        const now = Date.now();
        if (this.evaluationInFlight || now - this.lastEvaluationAt < 700) {
            return;
        }

        this.evaluationInFlight = true;
        this.lastEvaluationAt = now;

        try {
            const response = await fetch('/api/evaluate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    mudra_id: this.currentMudra.id,
                    landmarks
                })
            });

            const data = await response.json();
            if (!response.ok) {
                this.practiceFeedback.textContent = data.error || 'Evaluation failed.';
                return;
            }

            this.latestFeedback = {
                text: data.feedback,
                status: data.status,
                score: data.score
            };

            this.practiceFeedback.textContent = `Avg Error: ${data.score} deg | Error: ${data.error_percentage}%`;

            if (data.status === 'success') {
                document.getElementById('result').innerHTML = `<div class="result correct">${data.feedback}</div>`;
            } else if (data.status === 'warning') {
                document.getElementById('result').innerHTML = `<div class="result incorrect">${data.feedback}</div>`;
            } else {
                document.getElementById('result').innerHTML = `<div class="result incorrect">${data.feedback}</div>`;
            }

            this.currentUser.summary = data.summary;
            this.currentUser.progress = data.progress;
            this.currentUser.feedback = data.feedbackItems;
            this.currentUser.email = data.username || this.currentUser.email;
            await this.refreshDashboardData();
            this.renderFeedback();
        } catch {
            this.practiceFeedback.textContent = 'Unable to evaluate practice right now.';
        } finally {
            this.evaluationInFlight = false;
        }
    }

    renderFeedback() {
        const summary = this.feedbackSummary;
        const list = this.feedbackList;

        if (!this.currentUser) {
            summary.innerHTML = '<div class="progress-item"><p>Sign in to see your practice feedback.</p></div>';
            list.innerHTML = '';
            return;
        }

        const data = this.currentUser.summary || { attempts: 0, successes: 0, success_rate: 0 };
        summary.innerHTML = `
            <div class="progress-item">
                <h3>${this.currentUser.displayName}</h3>
                <p>Attempts: ${data.attempts} | Successes: ${data.successes} | Success rate: ${data.success_rate}%</p>
                <p><strong>Latest:</strong> ${this.latestFeedback?.feedback || this.latestFeedback?.text || 'No feedback yet.'}</p>
            </div>
        `;

        const feedbackItems = this.currentUser.feedback || [];
        list.innerHTML = feedbackItems.length
            ? feedbackItems.map(item => `
                <div class="progress-item">
                    <h3>${this.getMudraName(item.mudra_id)}</h3>
                    <p>Status: ${item.status}</p>
                    <p>Score: ${Number(item.score).toFixed(1)} deg</p>
                    <p>${item.feedback}</p>
                </div>
            `).join('')
            : '<p>No feedback yet. Try a practice session.</p>';
    }

    getMudraName(mudraId) {
        const mudra = this.mudras.find(item => String(item.id) === String(mudraId));
        return mudra ? mudra.name : `Mudra ${mudraId}`;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    new KalaMudra();
});
