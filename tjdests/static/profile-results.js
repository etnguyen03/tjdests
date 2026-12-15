(() => {
    document.querySelectorAll('[data-profile-results]').forEach((section) => {
        let current;
        let controller;

        function close() {
            if (!current) return;
            current.form.querySelectorAll("select").forEach(select => select.tomselect?.destroy());
            current.form.remove();
            if (current.card) current.card.hidden = false;
            current = null;
        }

        section.addEventListener('click', async (event) => {
            const link = event.target.closest('[data-inline-result]');
            if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            controller?.abort();
            close();
            const request = new AbortController();
            controller = request;
            const card = link.closest('[data-result-card]');
            try {
                const response = await fetch(link.href, {signal: request.signal});
                if (!response.ok) throw new Error('Result editor unavailable');
                const page = new DOMParser().parseFromString(await response.text(), 'text/html');
                const form = page.querySelector('[data-result-editor]');
                if (!form) throw new Error('Result editor missing');
                if (request.signal.aborted) return;
                form.action = link.href;
                const cancel = document.createElement('button');
                cancel.type = 'button';
                cancel.className = 'btn btn-sm btn-link text-body-secondary';
                cancel.textContent = 'Cancel';
                cancel.addEventListener('click', () => {
                    close();
                    link.focus();
                });
                form.querySelector('[type="submit"]').parentElement.append(cancel);
                if (card) {
                    card.after(form);
                    card.hidden = true;
                } else {
                    section.querySelector('[data-new-result]').append(form);
                }
                current = {form, card};
                form.querySelectorAll('select').forEach(setupDropdown);
                const first = form.querySelector('select');
                (first?.tomselect?.control ?? first)?.focus();
            } catch (error) {
                if (error.name !== 'AbortError') window.location.assign(link.href);
            }
        });
    });
})();
