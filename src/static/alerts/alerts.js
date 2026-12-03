(function () {
    const container = document.getElementById('alert-toasts');
    const enableButton = document.getElementById('enable-notifications');
    const url = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/alerts/';
    const shown = new Set();
    let socket;
    let watched = [];

    function connect() {
        socket = new WebSocket(url);
        socket.onopen = sendWatch;
        socket.onmessage = (event) => handle(JSON.parse(event.data));
        socket.onclose = () => setTimeout(connect, 5000);
    }

    function send(data) {
        if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify(data));
        }
    }

    function sendWatch() {
        if (watched.length) {
            send({action: 'watch', symbols: watched});
        }
    }

    function handle(message) {
        if (message.type === 'alert.backlog') {
            message.items.forEach(show);
        } else if (message.type === 'alert.triggered') {
            show(message);
        } else if (message.type === 'tick') {
            document.dispatchEvent(new CustomEvent('price-tick', {detail: message}));
        }
    }

    function show(alert) {
        if (shown.has(alert.trigger_id)) {
            return;
        }
        shown.add(alert.trigger_id);

        const verb = alert.direction === 'above' ? 'rose above' : 'fell below';
        const title = 'Alert ' + alert.symbol;
        const text = alert.symbol + ' ' + verb + ' ' + alert.target + ' (price: ' + alert.price + ')';

        const toast = document.createElement('div');
        toast.className = 'toast text-bg-dark border border-secondary';
        toast.innerHTML =
            '<div class="toast-header text-bg-dark">' +
            '<strong class="me-auto"></strong>' +
            '<button type="button" class="btn-close btn-close-white" data-bs-dismiss="toast"></button>' +
            '</div>' +
            '<div class="toast-body"></div>';
        toast.querySelector('strong').textContent = title;
        toast.querySelector('.toast-body').textContent = text;
        toast.addEventListener('hidden.bs.toast', () => {
            toast.remove();
            send({action: 'ack', trigger_id: alert.trigger_id});
        });

        container.appendChild(toast);
        new bootstrap.Toast(toast, {autohide: false}).show();

        if ('Notification' in window && Notification.permission === 'granted') {
            new Notification(title, {body: text});
        }
    }

    if (enableButton) {
        const item = enableButton.parentElement;
        if (!('Notification' in window) || Notification.permission !== 'default') {
            item.remove();
        } else {
            enableButton.addEventListener('click', () => {
                Notification.requestPermission().then(() => item.remove());
            });
        }
    }

    document.addEventListener('watch-symbols', (event) => {
        watched = event.detail;
        sendWatch();
    });
    setInterval(sendWatch, 30000);

    connect();
})();
