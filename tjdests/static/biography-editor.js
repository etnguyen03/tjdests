(() => {
    const editor = document.querySelector('[data-biography-editor]');
    const source = editor?.querySelector('textarea[name="biography"]');
    if (!source) return;

    const tools = document.createElement('div');
    tools.className = 'biography-toolbar d-flex flex-wrap gap-1';
    tools.setAttribute('role', 'toolbar');
    tools.setAttribute('aria-label', 'Biography formatting');
    const preview = document.createElement('div');
    preview.className = 'student-bio biography-surface text-break';
    preview.setAttribute('aria-label', 'Formatted biography preview');
    const label = document.createElement('div');
    label.className = 'small text-body-secondary mb-2';
    label.textContent = 'Formatted preview';
    const content = document.createElement('div');
    preview.append(label, content);
    const frame = document.createElement('div');
    frame.className = 'biography-frame';
    source.before(frame);
    frame.append(tools, preview);
    source.hidden = true;

    let rich = false;
    let initialized = false;
    const supported = new Set(['P', 'DIV', 'BR', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'B', 'STRONG', 'I', 'EM', 'A', 'UL', 'OL', 'LI']);
    function markdown(node) {
        if (node.nodeType === Node.TEXT_NODE) {
            return node.textContent.replace(/[\\`*_[\]<>#~]/g, '\\$&');
        }
        const text = Array.from(node.childNodes, markdown).join('');
        const tag = node.nodeName;
        if (/^H[1-6]$/.test(tag)) return `

${'#'.repeat(Number(tag[1]))} ${text}

`;
        if (tag === 'P' || tag === 'DIV') return `

${text}

`;
        if (tag === 'UL' || tag === 'OL') {
            const items = [...node.children].filter(item => item.nodeName === 'LI');
            return '\n\n' + items.map((item, index) => {
                const marker = tag === 'OL' ? `${index + 1}. ` : '- ';
                return marker + markdown(item).trim().replaceAll('\n', '\n    ');
            }).join('\n') + '\n\n';
        }
        if (tag === 'BR') return '\n';
        if (tag === 'B' || tag === 'STRONG') return `**${text}**`;
        if (tag === 'I' || tag === 'EM') return `*${text}*`;
        if (tag === 'A') {
            const href = node.getAttribute('href');
            return /^(https?:|mailto:|\/|#)/i.test(href || '') ? `[${text}](<${href.replaceAll('>', '%3E')}>)` : text;
        }
        return text;
    }

    function setMode(visual) {
        rich = visual;
        source.hidden = true;
        content.contentEditable = rich ? 'true' : 'false';
        content.setAttribute('aria-label', 'Biography');
        content.setAttribute('role', rich ? 'textbox' : 'region');
        label.textContent = rich ? 'Biography editor' : 'Formatted preview';
        tools.classList.toggle('d-none', !rich);
    }

    function showLocalDraft() {
        // Build the supported Markdown subset as DOM nodes. Draft text never leaves the browser.
        const inline = (parent, text) => {
            const pattern = /\\(.)|\*\*([^*]+)\*\*|\*([^*]+)\*|\[([^\]]+)\]\(<(https?:\/\/[^>]+)>\)/g;
            let end = 0;
            for (const match of text.matchAll(pattern)) {
                parent.append(text.slice(end, match.index));
                if (match[1]) parent.append(match[1]);
                else {
                    const element = document.createElement(match[2] ? 'strong' : match[3] ? 'em' : 'a');
                    if (match[5]) element.href = match[5];
                    inline(element, match[2] || match[3] || match[4]);
                    parent.append(element);
                }
                end = match.index + match[0].length;
            }
            parent.append(text.slice(end));
        };

        content.replaceChildren();
        let list;
        for (const line of source.value.split('\n')) {
            const item = /^(-|\d+\.) (.*)$/.exec(line);
            if (item) {
                const tag = item[1] === '-' ? 'UL' : 'OL';
                if (list?.tagName !== tag) {
                    list = document.createElement(tag);
                    content.append(list);
                }
                const entry = document.createElement('li');
                inline(entry, item[2]);
                list.append(entry);
                continue;
            }
            list = null;
            if (!line) continue;
            const heading = /^(#{1,6}) (.*)$/.exec(line);
            const element = document.createElement(heading ? `h${heading[1].length}` : 'p');
            inline(element, heading ? heading[2] : line);
            content.append(element);
        }
        const compatible = !/^(?:\s*[+*>] |\s*```|.*\|.*\|)/m.test(source.value);
        if (!initialized) setMode(compatible);
        initialized = true;
    }

    let timer;
    let controller;
    async function render() {
        if (!editor.dataset.biographyEditor) {
            if (!rich) showLocalDraft();
            return;
        }
        controller?.abort();
        controller = new AbortController();
        const data = new URLSearchParams({
            biography: source.value,
            csrfmiddlewaretoken: source.form.elements.csrfmiddlewaretoken.value,
        });
        try {
            const response = await fetch(editor.dataset.biographyEditor, {
                method: 'POST', body: data, signal: controller.signal,
            });
            if (response.ok) {
                const html = await response.text();
                if (rich) return;
                content.innerHTML = html;
                const compatible = Array.from(content.querySelectorAll('*')).every(node => supported.has(node.tagName));
                if (!initialized) setMode(compatible);
                initialized = true;
            }
        } catch (error) {
            if (error.name !== 'AbortError') showLocalDraft();
        }
    }

    function button(labelText, action) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn btn-sm btn-outline-secondary';
        button.textContent = labelText;
        button.title = labelText;
        button.addEventListener('pointerdown', (event) => event.preventDefault());
        button.addEventListener('click', action);
        tools.append(button);
        return button;
    }

    function command(name, value) {
        content.focus();
        document.execCommand(name, false, value);
        content.dispatchEvent(new Event('input'));
    }

    button('Text', () => command('formatBlock', 'p'));
    button('Title', () => command('formatBlock', 'h1'));
    button('Heading', () => command('formatBlock', 'h2'));
    button('Bold', () => command('bold'));
    button('Italic', () => command('italic'));
    button('Bullets', () => command('insertUnorderedList'));
    button('Numbered list', () => command('insertOrderedList'));
    function webAddress(value) {
        const text = value.trim();
        try {
            const url = new URL(/^www\./i.test(text) ? `https://${text}` : text);
            return ['https:', 'http:'].includes(url.protocol) ? url.href : null;
        } catch {
            return null;
        }
    }

    const linkPanel = document.createElement('div');
    linkPanel.className = 'biography-link-panel gap-2 p-2 border-bottom';
    linkPanel.hidden = true;
    linkPanel.innerHTML = '<input type="text" inputmode="url" class="form-control form-control-sm" aria-label="Link address" placeholder="https://example.com"><button type="button" class="btn btn-sm btn-outline-primary">Add link</button><button type="button" class="btn btn-sm btn-outline-secondary">Cancel</button>';
    tools.after(linkPanel);
    const [address, apply, cancel] = linkPanel.children;
    let selectionRange;

    function closeLink() {
        linkPanel.hidden = true;
        if (!selectionRange || !content.contains(selectionRange.commonAncestorContainer)) return;
        content.focus();
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(selectionRange);
        selectionRange = null;
    }

    function addLink() {
        const url = webAddress(address.value);
        if (!url) {
            address.setCustomValidity('Enter an https:// or http:// address.');
            address.reportValidity();
            return;
        }
        closeLink();
        command('createLink', url);
    }

    button('Link', () => {
        const selection = window.getSelection();
        if (!selection.rangeCount || selection.isCollapsed ||
            !content.contains(selection.anchorNode) || !content.contains(selection.focusNode)) return;
        selectionRange = selection.getRangeAt(0).cloneRange();
        address.value = webAddress(selection.toString()) || '';
        address.setCustomValidity('');
        linkPanel.hidden = false;
        address.focus();
        address.select();
    });
    address.addEventListener('input', () => address.setCustomValidity(''));
    linkPanel.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' || event.key === 'Enter' && event.target === address) {
            event.preventDefault();
            if (event.key === 'Escape') closeLink();
            else addLink();
        }
    });
    apply.addEventListener('click', addLink);
    cancel.addEventListener('click', closeLink);

    editor.closest('[data-profile-draft]')?.addEventListener('profile-draft-reset', () => {
        rich = false;
        initialized = false;
        showLocalDraft();
    });

    content.addEventListener('input', () => {
        if (!rich) return;
        source.value = markdown(content).trim().replace(/\n{3,}/g, '\n\n');
        source.dispatchEvent(new Event('input', {bubbles: true}));
        source.form.querySelector('[type="submit"]').disabled = source.value.length > 1500;
        label.textContent = source.value.length > 1500 ? 'Biography exceeds 1,500 characters' : 'Biography editor';
    });
    content.addEventListener('paste', (event) => {
        event.preventDefault();
        const text = event.clipboardData.getData('text/plain');
        const url = webAddress(text);
        if (url && !/\s/.test(text.trim())) {
            const selection = window.getSelection();
            if (selection.isCollapsed) {
                const link = document.createElement('a');
                link.href = url;
                link.textContent = text.trim();
                command('insertHTML', link.outerHTML);
            } else {
                command('createLink', url);
            }
        } else {
            command('insertText', text);
        }
    });
    content.addEventListener('drop', (event) => event.preventDefault());
    content.addEventListener('keydown', (event) => {
        if (event.key !== ' ') return;
        const selection = window.getSelection();
        const text = selection.anchorNode;
        if (!selection.isCollapsed || text?.nodeType !== Node.TEXT_NODE) return;
        const token = text.textContent.slice(0, selection.anchorOffset);
        const candidate = token.match(/(?:^|\s)((?:https?:\/\/|www\.)[^\s]+)$/i)?.[1];
        const url = candidate && webAddress(candidate);
        if (url && !text.parentElement.closest('a')) {
            event.preventDefault();
            const end = selection.anchorOffset;
            selection.setBaseAndExtent(text, end - candidate.length, text, end);
            command('createLink', url);
            selection.collapseToEnd();
            command('insertText', ' ');
            return;
        }
        if (!/^#{1,6}$/.test(token) || !['DIV', 'P'].includes(text.parentElement.tagName)) return;
        event.preventDefault();
        selection.setBaseAndExtent(text, 0, text, token.length);
        command('delete');
        command('formatBlock', `h${token.length}`);
    });

    source.addEventListener('input', () => {
        source.form.querySelector('[type="submit"]').disabled = source.value.length > 1500;
        if (rich) return;
        clearTimeout(timer);
        controller?.abort();
        timer = setTimeout(render, 250);
    });
    render();
})();
