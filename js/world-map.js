// The preview remains a normal link to the original map without dialog support.
(() => {
    const viewer = document.querySelector('.map-viewer');
    if (!viewer?.showModal) return;

    const link = document.querySelector('.map-preview');
    const stage = viewer.querySelector('.map-stage');
    const status = viewer.querySelector('[role="status"]');
    const preview = new Image();
    const original = new Image();
    preview.alt = link.querySelector('img').alt;
    original.alt = preview.alt;
    const pointers = new Map();
    const width = 4096;
    const height = 2008;
    let scale, minimum, x, y;

    // Center short edges and keep the longer edges inside the pan limits.
    function bound(offset, space) {
        return space >= 0 ? space / 2 : Math.max(space, Math.min(0, offset));
    }

    function draw() {
        x = bound(x, stage.clientWidth - width * scale);
        y = bound(y, stage.clientHeight - height * scale);
        const image = stage.firstElementChild;
        image.style.width = width + 'px';
        image.style.height = height + 'px';
        image.style.transform = 'translate(' + x + 'px,' + y + 'px) scale(' + scale + ')';
    }

    function fit() {
        minimum = Math.min(stage.clientWidth / width, stage.clientHeight / height);
        scale = minimum;
        x = y = 0;
        draw();
    }

    // Keep the same landmark under the cursor or pinch midpoint.
    function zoom(factor, cx = stage.clientWidth / 2, cy = stage.clientHeight / 2) {
        const next = Math.max(minimum, Math.min(3, scale * factor));
        x = cx - (cx - x) * next / scale;
        y = cy - (cy - y) * next / scale;
        scale = next;
        draw();
    }

    original.onload = () => {
        status.textContent = '';
        stage.replaceChildren(original);
        draw();
    };
    original.onerror = () => {
        status.textContent = 'Full map unavailable. Showing the preview. Reopen to retry.';
    };
    link.setAttribute('aria-haspopup', 'dialog');
    link.addEventListener('click', event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (!original.naturalWidth) {
            preview.src = link.querySelector('img').currentSrc || link.querySelector('img').src;
            stage.replaceChildren(preview);
            status.textContent = 'Loading full map…';
            original.src = link.href;
        }
        viewer.showModal();
        fit();
    });
    viewer.addEventListener('close', () => pointers.clear());
    window.addEventListener('resize', () => {
        if (viewer.open) fit();
    });

    viewer.querySelector('[data-action="close"]').onclick = () => viewer.close();
    viewer.querySelector('[data-action="fit"]').onclick = fit;
    viewer.querySelector('[data-action="in"]').onclick = () => zoom(1.6);
    viewer.querySelector('[data-action="out"]').onclick = () => zoom(1 / 1.6);
    viewer.addEventListener('keydown', event => {
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        switch (event.key) {
            case '+': case '=': zoom(1.6); break;
            case '-': zoom(1 / 1.6); break;
            case '0': fit(); break;
            case 'ArrowLeft': x += 80; break;
            case 'ArrowRight': x -= 80; break;
            case 'ArrowUp': y += 80; break;
            case 'ArrowDown': y -= 80; break;
            default: return;
        }
        event.preventDefault();
        draw();
    });
    stage.addEventListener('wheel', event => {
        event.preventDefault();
        zoom(Math.exp(-event.deltaY * .002), event.offsetX, event.offsetY);
    }, { passive: false });

    function gesture() {
        const [a, b = a] = pointers.values();
        const rect = stage.getBoundingClientRect();
        return {
            x: (a.clientX + b.clientX) / 2 - rect.left,
            y: (a.clientY + b.clientY) / 2 - rect.top,
            distance: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY)
        };
    }

    stage.addEventListener('pointerdown', event => {
        if (event.button !== 0 || pointers.size >= 2) return;
        stage.setPointerCapture(event.pointerId);
        pointers.set(event.pointerId, event);
    });
    stage.addEventListener('pointermove', event => {
        if (!pointers.has(event.pointerId)) return;
        const before = gesture();
        pointers.set(event.pointerId, event);
        const after = gesture();
        x += after.x - before.x;
        y += after.y - before.y;
        if (before.distance) zoom(after.distance / before.distance, after.x, after.y);
        else draw();
    });
    stage.addEventListener('lostpointercapture', event => pointers.delete(event.pointerId));
})();
