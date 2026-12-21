async function fetchInclude(path) {
    const response = await fetch(path);

    if (!response.ok) {
        throw new Error(`Unable to load ${path}: ${response.status}`);
    }

    return response.text();
}

async function loadIncludes() {
    try {
        const headerPlaceholder = document.getElementById('header-placeholder');
        const footerPlaceholder = document.getElementById('footer-placeholder');

        const requests = [];

        if (headerPlaceholder) {
            requests.push(
                fetchInclude('/partials/header').then((markup) => {
                    headerPlaceholder.innerHTML = markup;
                    initializeNavigation();
                    initializeCurrentPage();
                    initializeHeaderScroll();
                })
            );
        }

        if (footerPlaceholder) {
            requests.push(
                fetchInclude('/partials/footer').then((markup) => {
                    footerPlaceholder.innerHTML = markup;
                    initializeCopyrightYear();
                })
            );
        }

        await Promise.all(requests);
    } catch (error) {
        console.error('Iron Quill Games site include error:', error);
    }
}

function initializeNavigation() {
    const navToggle = document.querySelector('[data-nav-toggle]');
    const navMenu = document.querySelector('[data-nav-menu]');

    if (!navToggle || !navMenu) return;

    const closeNavigation = () => {
        navToggle.setAttribute('aria-expanded', 'false');
        navToggle.setAttribute('aria-label', 'Open navigation');
        navMenu.classList.remove('is-open');
    };

    navToggle.addEventListener('click', () => {
        const isExpanded = navToggle.getAttribute('aria-expanded') === 'true';
        const nextState = !isExpanded;

        navToggle.setAttribute('aria-expanded', String(nextState));
        navToggle.setAttribute('aria-label', nextState ? 'Close navigation' : 'Open navigation');
        navMenu.classList.toggle('is-open', nextState);
    });

    navMenu.querySelectorAll('a').forEach((link) => {
        link.addEventListener('click', closeNavigation);
    });

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && navMenu.classList.contains('is-open')) {
            closeNavigation();
            navToggle.focus();
        }
    });

    const closeIfOutside = (event) => {
        if (navMenu.classList.contains('is-open') &&
            !navMenu.contains(event.target) && !navToggle.contains(event.target)) {
            closeNavigation();
        }
    };
    document.addEventListener('click', closeIfOutside);
    document.addEventListener('focusin', closeIfOutside);
    window.matchMedia('(max-width: 980px)').addEventListener('change', closeNavigation);
}

function initializeCurrentPage() {
    const currentPage = document.body.dataset.page;

    if (!currentPage) return;

    const navLink = document.querySelector(`[data-nav="${currentPage}"]`);

    if (navLink) {
        navLink.setAttribute('aria-current', 'page');
    }
}

function initializeHeaderScroll() {
    const header = document.querySelector('[data-header]');

    if (!header) return;

    const setHeaderState = () => {
        header.classList.toggle('is-scrolled', window.scrollY > 8);
    };

    setHeaderState();
    window.addEventListener('scroll', setHeaderState, { passive: true });
}

function initializeCopyrightYear() {
    document.querySelectorAll('[data-year]').forEach((element) => {
        element.textContent = new Date().getFullYear();
    });
}

function startIncludes() {
    loadIncludes();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', startIncludes, { once: true });
} else {
    startIncludes();
}
