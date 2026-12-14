document.addEventListener('DOMContentLoaded', () => {
    const root = document.getElementById('tagFilters');
    if (!root) return;

    const checkboxes = root.querySelectorAll('.filter-checkbox');
    const groups = root.querySelectorAll('.filter-group');
    const pageType = document.body.dataset.pageType || 'all';
    const STORAGE_KEY = 'filterState_modern_v1_' + pageType;

    let saved = {};
    try {
        saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
    } catch (e) {}

    checkboxes.forEach(cb => {
        if (Object.prototype.hasOwnProperty.call(saved, cb.value)) {
            cb.checked = !!saved[cb.value];
        }
    });

    groups.forEach(group => {
        group.addEventListener('toggle', () => {
            if (group.open) {
                groups.forEach(other => {
                    if (other !== group && other.open) other.open = false;
                });
            }
        });

        const master = group.querySelector('.group-master-cb');
        if (master) {
            master.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                const boxes = [...group.querySelectorAll('.filter-checkbox')];
                const allOn = boxes.length > 0 && boxes.every(b => b.checked);
                boxes.forEach(b => { b.checked = !allOn; });
                applyFilters();
            });
        }
    });

    document.addEventListener('click', (e) => {
        if (!root.contains(e.target)) {
            groups.forEach(g => { g.open = false; });
        }
    });

    function applyFilters() {
        const galleryItems = document.querySelectorAll('.gallery-item');
        const emptyCells = document.querySelectorAll('.empty-cell');
        const authorCells = document.querySelectorAll('.author-cell');
        const authorRows = document.querySelectorAll('.author-row, .author-block');

        const activeTags = new Set();
        const activeNews = new Set();
        let anyTagFilterExists = false;

        checkboxes.forEach(cb => {
            if (cb.classList.contains('new-checkbox')) {
                if (cb.checked) activeNews.add(cb.value);
            } else {
                anyTagFilterExists = true;
                if (cb.checked) activeTags.add(cb.value);
            }
        });

        const hasActiveTagFilter = activeTags.size > 0;
        const hasNewCheckboxes = root.querySelectorAll('.new-checkbox').length > 0;

        function isTagVisible(tags) {
            if (!anyTagFilterExists) return true;
            if (!hasActiveTagFilter) return false;
            if (tags.length === 0) return true;
            return tags.some(t => activeTags.has(t));
        }

        // 1. Картинки
        galleryItems.forEach(item => {
            const tags = (item.dataset.tags || '').split(/\s+/).filter(Boolean);
            const newIdx = item.dataset.new;

            const tagOk = isTagVisible(tags);

            let newOk = true;
            if (newIdx !== undefined && newIdx !== '' && hasNewCheckboxes) {
                newOk = activeNews.has('new_' + newIdx);
            }

            item.style.display = (tagOk && newOk) ? '' : 'none';
        });

        // 2. Пустые ячейки
        emptyCells.forEach(cell => {
            const host = cell.closest('.author-cell') || cell;
            const tags = (host.dataset.tags || cell.dataset.tags || '').split(/\s+/).filter(Boolean);
            const tagOk = isTagVisible(tags);
            host.style.display = tagOk ? '' : 'none';
        });

        // 3. Обёртки .author-cell с картинками
        authorCells.forEach(cell => {
            if (cell.querySelector('.empty-cell')) return;
            const hasVisible = [...cell.querySelectorAll('.gallery-item')]
                .some(el => el.style.display !== 'none');
            cell.style.display = hasVisible ? '' : 'none';
        });

        // 4. Строки/блоки авторов
        authorRows.forEach(row => {
            const hasCells = row.querySelector('.author-cell') !== null;
            const visible = hasCells
                ? [...row.querySelectorAll('.author-cell')].some(c => c.style.display !== 'none')
                : [...row.querySelectorAll('.gallery-item')].some(el => el.style.display !== 'none');
            row.style.display = visible ? '' : 'none';
        });

        const state = {};
        checkboxes.forEach(cb => { state[cb.value] = cb.checked; });
        localStorage.setItem(STORAGE_KEY, JSON.stringify(state));

        updateGroupCounts();
    }

    function updateGroupCounts() {
        groups.forEach(group => {
            const boxes = [...group.querySelectorAll('.filter-checkbox')];
            const checked = boxes.filter(b => b.checked).length;
            const badge = group.querySelector('.filter-count');
            if (badge) {
                badge.textContent = checked + '/' + boxes.length;
                badge.classList.toggle('partial', checked !== boxes.length);
                badge.classList.toggle('none', checked === 0);
            }
            const master = group.querySelector('.group-master-cb');
            if (master) {
                let state = 'none';
                if (boxes.length > 0 && checked === boxes.length) state = 'all';
                else if (checked > 0) state = 'partial';
                master.dataset.state = state;
                master.title = state === 'partial'
                    ? 'Выбрано частично'
                    : (state === 'all' ? 'Выбрано всё' : 'Не выбрано ничего');
                master.setAttribute('aria-label', master.title);
            }
        });
    }

    checkboxes.forEach(cb => cb.addEventListener('change', applyFilters));
    applyFilters();
});