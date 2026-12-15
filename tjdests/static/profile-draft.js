(() => {
    const draft = document.querySelector('[data-profile-draft]');
    if (!draft) return;

    const form = draft.querySelector('[data-draft-fields] form');
    const fields = [...form.querySelectorAll('input:not([type="hidden"]):not([type="submit"]), textarea, select')];
    const submit = form.querySelector('[type="submit"]');
    const status = draft.querySelector('[data-draft-status]');
    const key = `tjdests:profile-draft:${draft.dataset.profileDraft}`;
    const baseline = Object.fromEntries(fields.map((field) => [
        field.name, field.type === 'checkbox' ? field.checked : field.value,
    ]));

    let savedAttending = baseline.attending_decision;
    function restore(values) {
        for (const field of fields) {
            if (!Object.hasOwn(values, field.name)) continue;
            if (field.name === 'attending_decision') savedAttending = values[field.name];
            if (field.type === 'checkbox') field.checked = values[field.name] === true;
            else {
                field.value = values[field.name];
                field.tomselect?.setValue(field.value, true);
            }
            if (field.tagName === "TEXTAREA") field.dispatchEvent(new Event("input"));
        }
    }

    function save() {
        const values = Object.fromEntries(fields.map((field) => [
            field.name, field.type === 'checkbox' ? field.checked : field.value,
        ]));
        try {
            localStorage.setItem(key, JSON.stringify(values));
            status.textContent = 'Draft saved in this browser.';
        } catch {
            status.textContent = 'Browser storage is unavailable. Changes are kept while this page is open.';
        }
    }

    form.addEventListener('submit', (event) => {
        event.preventDefault();
        save();
    });
    form.addEventListener('input', save);
    form.addEventListener('change', (event) => {
        if (event.target.name === 'attending_decision') savedAttending = event.target.value;
        save();
    });
    draft.querySelector('[data-clear-draft]').addEventListener('click', () => {
        restore(baseline);
        draft.dispatchEvent(new Event('profile-draft-reset'));
        try {
            localStorage.removeItem(key);
            status.textContent = 'Draft reset.';
        } catch {
            status.textContent = 'Fields reset. Browser storage is unavailable.';
        }
    });

    try {
        const saved = JSON.parse(localStorage.getItem(key));
        if (saved && typeof saved === 'object') restore(saved);
    } catch {
        // The form remains usable if storage is blocked or the draft is unreadable.
    }
    if (submit.tagName === 'INPUT') submit.value = 'Save draft';
    else submit.textContent = 'Save draft';
    draft.querySelector('[data-draft-fields]').disabled = false;

    draft.querySelectorAll('[data-draft-collection]').forEach((section) => {
        const resultsForm = section.querySelector('[data-draft-entry]');
        const resultsList = section.querySelector('[data-local-results]');
        const resultsStatus = section.querySelector('[data-local-results-status]');
        const resultFields = [...resultsForm.querySelectorAll('select, input[type="number"]')];
        const college = resultsForm.elements.college;
        const resultKey = `${key}:${section.dataset.draftCollection}`;
        let results = [];
        let editing = null;
        const entryHome = resultsForm.parentElement;
        const cancelEdit = document.createElement('button');
        cancelEdit.type = 'button';
        cancelEdit.className = 'btn btn-sm btn-link text-body-secondary';
        cancelEdit.textContent = 'Cancel';
        cancelEdit.hidden = true;
        resultsForm.querySelector('[type="submit"]').after(cancelEdit);

        function resetEntry() {
            editing = null;
            entryHome.append(resultsForm);
            resultsForm.reset();
            resultFields.forEach(field => field.tomselect?.clear(true));
            cancelEdit.hidden = true;
        }

        cancelEdit.addEventListener('click', () => {
            resetEntry();
            renderResults();
        });
        try {
            const saved = JSON.parse(localStorage.getItem(resultKey));
            if (Array.isArray(saved)) results = saved;
        } catch {
            // the results form can still be used for this visit.
        }

        function renderResults() {
            if (college) {
                const attending = form.elements.attending_decision;
                const current = attending.value || savedAttending;
                attending.tomselect?.destroy();
                for (const option of [...attending.options]) {
                    if (option.dataset.local) option.remove();
                }
                for (const result of results) {
                    if (!result.values.admission_status.endsWith('ADMIT')) continue;
                    const option = new Option(result.labels[0], `draft:${result.values.college}`);
                    option.dataset.local = 'true';
                    attending.add(option);
                }
                attending.value = [...attending.options].some(option => option.value === current) ? current : '';
                savedAttending = attending.value;
                setupDropdown(attending);
            }
            if (resultsForm.parentElement !== entryHome) entryHome.append(resultsForm);
            resultsList.replaceChildren();
            results.forEach((result, index) => {
                const row = document.createElement('li');
                row.className = 'college-result-card d-flex flex-wrap align-items-start gap-2';
                const description = document.createElement('div');
                description.className = 'me-auto';
                {
                    const title = document.createElement('h4');
                    title.className = 'h6 mb-1';
                    title.textContent = result.labels[0];
                    const details = document.createElement('div');
                    details.className = 'small text-body-secondary';
                    details.textContent = result.labels.slice(1).join(' / ');
                    description.append(title, details);
                }
                row.append(description);
                for (const [label, action] of [
                    ['Edit', () => {
                        resetEntry();
                        renderResults();
                        editing = index;
                        resultFields.forEach(field => {
                            field.value = result.values[field.name];
                            field.tomselect?.setValue(result.values[field.name], true);
                        });
                        resultsList.children[index].after(resultsForm);
                        resultsList.children[index].hidden = true;
                        cancelEdit.hidden = false;
                        (resultFields[0].tomselect?.control ?? resultFields[0]).focus();
                    }],
                    ['Remove', () => {
                        results.splice(index, 1);
                        resetEntry();
                        saveResults();
                    }],
                ]) {
                    const control = document.createElement('button');
                    control.type = 'button';
                    control.className = 'btn btn-sm btn-outline-secondary';
                    control.textContent = label;
                    control.addEventListener('click', action);
                    row.append(control);
                }
                resultsList.append(row);
            });
        }

        function saveResults() {
            try {
                localStorage.setItem(resultKey, JSON.stringify(results));
                resultsStatus.textContent = 'Saved in this browser.';
            } catch {
                resultsStatus.textContent = 'Browser storage is unavailable. Results are kept while this page is open.';
            }
            renderResults();
            if (college) save();
        }

        resultsForm.addEventListener('submit', (event) => {
            event.preventDefault();
            const values = Object.fromEntries(resultFields.map(field => [field.name, field.value]));
            if (Object.values(values).some(value => !value)) return;
            if (college && results.some((result, index) => index !== editing && result.values.college === values.college)) {
                resultsStatus.textContent = 'This college is already in your draft results. Use Edit to update it.';
                return;
            }
            if (!college) {
                const type = values.exam_type;
                const score = Number(values.exam_score);
                const sectionScore = type.startsWith('SAT2_') || ['SAT_MATH', 'SAT_EBRW'].includes(type);
                const bounds = type.startsWith('ACT_') ? [1, 36] : type.startsWith('AP_') ? [1, 5] :
                    type === 'SAT_TOTAL' ? [400, 1600] : sectionScore ? [200, 800] : [0, 32767];
                if (!Number.isInteger(score) || score < bounds[0] || score > bounds[1] ||
                    ((sectionScore || type === 'SAT_TOTAL') && score % 10 !== 0)) {
                    resultsStatus.textContent = 'Enter a valid score for this exam.';
                    return;
                }
            }
            const result = {values, labels: resultFields.map(field => field.selectedOptions?.[0]?.textContent ?? field.value)};
            if (editing === null) results.push(result);
            else results[editing] = result;
            const wasEditing = editing !== null;
            resetEntry();
            saveResults();
            if (wasEditing) return;
            (college?.tomselect?.control ?? resultFields[0]).focus();
        });
        resultsForm.querySelector('fieldset').disabled = false;
        resultsForm.querySelectorAll('select').forEach(setupDropdown);
        renderResults();
    });
})();
