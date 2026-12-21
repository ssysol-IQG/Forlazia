const year = document.querySelector('[data-year]');
if (year) {
    year.textContent = new Date().getFullYear();
}

const revealItems = document.querySelectorAll('.reveal');
if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add('is-visible');
                observer.unobserve(entry.target);
            }
        });
    }, { threshold: 0.15 });
    revealItems.forEach((item) => {
        item.classList.add("reveal-pending");
        observer.observe(item);
    });
} else {
    revealItems.forEach((item) => item.classList.add('is-visible'));
}

// Load MailerLite only on request. The original links work without this script.
const newsletterForm = 'I26xu5';
let newsletterLoader;
let newsletterOpening = false;

function loadNewsletter() {
    if (newsletterLoader) return newsletterLoader;

    // MailerLite discovers click-triggered forms by scanning the page at startup.
    const trigger = document.createElement('button');
    trigger.hidden = true;
    trigger.type = 'button';
    trigger.className = 'ml-onclick-form';
    trigger.setAttribute('onclick', `ml('show', '${newsletterForm}', true)`);
    document.body.append(trigger);

    window.ml = window.ml || function () {
        (window.ml.q = window.ml.q || []).push(arguments);
    };
    window.ml('account', '2277674');
    newsletterLoader = document.createElement('script');
    newsletterLoader.src = 'https://assets.mailerlite.com/js/universal.js';
    newsletterLoader.onerror = () => { newsletterLoader.dataset.failed = 'true'; };
    document.head.append(newsletterLoader);
    return newsletterLoader;
}

document.addEventListener('click', async (event) => {
    const link = event.target.closest('a[data-newsletter]');
    if (!link || event.defaultPrevented || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.altKey || event.button !== 0) return;

    const status = link.closest('.mailerlite-form, .site-footer')?.querySelector('[data-newsletter-status]');
    if (!status) return;
    event.preventDefault();
    if (newsletterOpening) return;

    newsletterOpening = true;
    link.setAttribute('aria-busy', 'true');
    status.textContent = 'Opening the signup form…';
    try {
        const loader = loadNewsletter();
        const deadline = Date.now() + 8000;
        let requested = false;
        while (!loader.dataset.failed && Date.now() < deadline) {
            if (!requested && window.ml?.fn?.popups?.[newsletterForm]) {
                requested = true;
                window.ml('show', newsletterForm, true);
            }
            // The provider fetches the popup separately after the loader is ready.
            const popup = document.querySelector(
                `iframe[src^="https://assets.mailerlite.com/jsonp/2277674/forms/${newsletterForm}/content"]`
            );
            if (requested && popup?.getClientRects().length) {
                popup.title = 'Join the Adventurer’s List';
                popup.focus({ preventScroll: true });
                status.textContent = '';
                return;
            }
            await new Promise(resolve => setTimeout(resolve, 100));
        }
        throw new Error('Signup unavailable');
    } catch {
        const fallback = document.createElement('a');
        fallback.href = link.href;
        fallback.textContent = 'Open the signup form on MailerLite';
        status.replaceChildren('The popup couldn’t load. ', fallback);
    } finally {
        link.removeAttribute('aria-busy');
        newsletterOpening = false;
    }
});

// Keep the section links visible without JavaScript and on wider screens.
const contents = document.querySelector('.lore-contents');
if (contents) {
    const compact = window.matchMedia('(max-width: 980px)');
    const label = contents.querySelector('.eyebrow');
    const list = contents.querySelector('ul');
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = label.className;
    toggle.textContent = label.textContent;
    toggle.setAttribute('aria-controls', list.id);

    function setExpanded(expanded) {
        toggle.setAttribute('aria-expanded', String(expanded));
        list.hidden = !expanded;
    }

    function syncContents() {
        if (compact.matches) {
            label.replaceWith(toggle);
            setExpanded(list.contains(document.activeElement));
        } else {
            toggle.replaceWith(label);
            setExpanded(true);
        }
    }

    toggle.addEventListener('click', () => setExpanded(list.hidden));
    contents.addEventListener('keydown', (event) => {
        if (compact.matches && event.key === 'Escape' && !list.hidden) {
            setExpanded(false);
            toggle.focus();
        }
    });
    list.addEventListener('click', (event) => {
        if (compact.matches && event.target.closest('a') && !event.ctrlKey &&
            !event.metaKey && !event.shiftKey && !event.altKey) {
            setExpanded(false);
        }
    });
    compact.addEventListener('change', syncContents);
    syncContents();

    // Font metrics can change the height of sections above a shared link.
    const initialSection = document.getElementById(location.hash.slice(1));
    if (initialSection?.matches('.lore-page > section')) {
        const initialScroll = new AbortController();
        document.documentElement.style.scrollBehavior = 'auto';
        const cancel = () => {
            initialScroll.abort();
            document.documentElement.style.removeProperty('scroll-behavior');
        };
        for (const type of ['keydown', 'pointerdown', 'wheel', 'touchstart']) {
            window.addEventListener(type, cancel, { passive: true, signal: initialScroll.signal });
        }
        window.addEventListener('load', async () => {
            await document.fonts.ready;
            await new Promise(requestAnimationFrame);
            if (!initialScroll.signal.aborted && initialSection.matches(':target')) {
                initialSection.scrollIntoView({ behavior: 'instant' });
            }
            cancel();
        }, { once: true });
    }
}
