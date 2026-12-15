document.addEventListener('DOMContentLoaded', () => {
    const btn = document.getElementById('siteSettingsBtn');
    const panel = document.getElementById('site-settings-panel');
    const emptyCb = document.getElementById('toggleEmptyCells');
    const wrapCb = document.getElementById('toggleWrap');

    if (!btn || !panel || !emptyCb || !wrapCb) return;

    const KEY_EMPTY = 'siteShowEmptyCells';
    const KEY_WRAP = 'siteWrapImages';

    const savedEmpty = localStorage.getItem(KEY_EMPTY);
    const savedWrap = localStorage.getItem(KEY_WRAP);

    // По умолчанию: пустые ячейки показываются, перенос выключен
    emptyCb.checked = savedEmpty === null ? true : savedEmpty === 'true';
    wrapCb.checked = savedWrap === 'true';

    function applyEmpty() {
        document.body.classList.toggle('site-hide-empty', !emptyCb.checked);
        localStorage.setItem(KEY_EMPTY, emptyCb.checked ? 'true' : 'false');
    }

    function applyWrap() {
        document.body.classList.toggle('site-wrap', wrapCb.checked);
        localStorage.setItem(KEY_WRAP, wrapCb.checked ? 'true' : 'false');
    }

    emptyCb.addEventListener('change', applyEmpty);
    wrapCb.addEventListener('change', applyWrap);

    applyEmpty();
    applyWrap();

    // Открытие/закрытие панели
    btn.addEventListener('click', (e) => {
        e.stopPropagation();
        panel.classList.toggle('open');
    });

    document.addEventListener('click', (e) => {
        if (!panel.contains(e.target) && e.target !== btn) {
            panel.classList.remove('open');
        }
    });
});