(function () {
    const input = document.getElementById('id_symbol');
    const hint = document.getElementById('price-hint');
    const url = hint.dataset.url;

    function showPrice() {
        const symbol = input.value.trim();
        hint.textContent = '';
        if (!symbol) {
            return;
        }
        fetch(url.replace('SYMBOL', encodeURIComponent(symbol)))
            .then((response) => (response.ok ? response.json() : Promise.reject()))
            .then((data) => {
                if (input.value.trim() === symbol) {
                    hint.textContent = 'Current price of ' + data.symbol + ': ' + data.price;
                }
            })
            .catch(() => {});
    }

    input.addEventListener('change', showPrice);
    showPrice();

    document.querySelectorAll('time[datetime]').forEach((element) => {
        const date = new Date(element.getAttribute('datetime'));
        element.textContent = date.toLocaleString('en-GB', {dateStyle: 'medium', timeStyle: 'short'});
    });
})();
