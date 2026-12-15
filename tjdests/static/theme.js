(function () {
    const preference = window.matchMedia('(prefers-color-scheme: dark)');
    let savedTheme = null;
    try {
        savedTheme = localStorage.getItem('theme');
    } catch (error) {
    }
    if (savedTheme !== 'light' && savedTheme !== 'dark') savedTheme = null;

    function applyTheme(theme) {
        document.documentElement.setAttribute('data-bs-theme', theme);
        const button = document.getElementById('theme-toggle');
        if (button) {
            button.textContent = theme === 'dark' ? 'Light mode' : 'Dark mode';
        }
    }

    applyTheme(savedTheme || (preference.matches ? 'dark' : 'light'));
    preference.addEventListener('change', function () {
        if (!savedTheme) applyTheme(preference.matches ? 'dark' : 'light');
    });
    document.addEventListener('DOMContentLoaded', function () {
        applyTheme(document.documentElement.getAttribute('data-bs-theme'));
        const button = document.getElementById('theme-toggle');
        if (!button) return;

        button.addEventListener('click', function () {
            savedTheme = document.documentElement.getAttribute('data-bs-theme') === 'dark' ? 'light' : 'dark';
            applyTheme(savedTheme);
            try {
                localStorage.setItem('theme', savedTheme);
            } catch (error) {
            }
        });
    });
})();
