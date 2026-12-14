const sizeSlider = document.getElementById('sizeSlider');
if (sizeSlider) {
    // Определяем, где мы находимся
    const pageType = document.body.dataset.pageType || 'all';
    const STORAGE_KEY = 'thumbSize_' + pageType;

    const savedSize = localStorage.getItem(STORAGE_KEY) || '320';
    sizeSlider.value = savedSize;
    document.documentElement.style.setProperty('--thumb-size', savedSize + 'px');

    sizeSlider.addEventListener('input', function () {
        const val = this.value + 'px';
        document.documentElement.style.setProperty('--thumb-size', val);
        localStorage.setItem(STORAGE_KEY, this.value);
    });
}