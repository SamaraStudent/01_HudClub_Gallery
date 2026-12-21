(function () {
    const KEY = 'hiddenStudents';

    function loadHidden() {
        try {
            const raw = localStorage.getItem(KEY);
            if (!raw) return new Set();
            const arr = JSON.parse(raw);
            return new Set(Array.isArray(arr) ? arr : []);
        } catch (e) {
            return new Set();
        }
    }

    function saveHidden(set) {
        localStorage.setItem(KEY, JSON.stringify([...set]));
    }

    function initIndex() {
        const cbs = document.querySelectorAll('.user-vis-cb');
        if (!cbs.length) return;

        const hidden = loadHidden();

        function updateCounter() {
            const on = [...cbs].filter(c => c.checked).length;
            const el = document.getElementById('visCounter');
            if (el) el.textContent = `Видно: ${on} / ${cbs.length}`;
        }

        cbs.forEach(cb => {
            const id = cb.dataset.fromId;
            cb.checked = !hidden.has(id);

            cb.addEventListener('change', () => {
                if (cb.checked) hidden.delete(id);
                else hidden.add(id);
                saveHidden(hidden);
                updateCounter();
            });
        });

        const btnOn = document.getElementById('visAllOn');
        const btnOff = document.getElementById('visAllOff');

        if (btnOn) btnOn.addEventListener('click', () => {
            cbs.forEach(cb => { cb.checked = true; hidden.delete(cb.dataset.fromId); });
            saveHidden(hidden);
            updateCounter();
        });

        if (btnOff) btnOff.addEventListener('click', () => {
            cbs.forEach(cb => { cb.checked = false; hidden.add(cb.dataset.fromId); });
            saveHidden(hidden);
            updateCounter();
        });

        updateCounter();
    }

    function initAllPhotos() {
        const rows = document.querySelectorAll('.author-row[data-from-id]');
        const hidden = loadHidden();

        if (hidden.size) {
            rows.forEach(row => {
                if (hidden.has(row.dataset.fromId)) {
                    row.classList.add('student-hidden');
                }
            });
        }

        const btn = document.getElementById('navListBtn');
        if (btn && hidden.size > 0) {
            btn.classList.add('btn-list-warn');
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        const pageType = document.body.dataset.pageType || 'index';
        if (pageType === 'index') initIndex();
        if (pageType === 'all') initAllPhotos();
    });
})();