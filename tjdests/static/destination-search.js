function initializeScatterCharts(root = document) {
    root.querySelectorAll('.scatter-chart').forEach((chart) => {
        if (chart.dataset.initialized) return;
        chart.dataset.initialized = 'true';
        const points = [...chart.querySelectorAll('circle[data-sat]')];
        const svg = chart.querySelector('svg');
        const info = chart.querySelector('.scatter-info');
        let activePoint;

        function inspect(point) {
            if (activePoint) {
                activePoint.setAttribute('r', '6');
                activePoint.removeAttribute('stroke');
            }
            activePoint = point;
            if (point) {
                point.setAttribute('r', '8');
                point.setAttribute('stroke', 'currentColor');
                point.setAttribute('stroke-width', '2');
                info.textContent = `GPA ${point.dataset.gpa} / SAT ${point.dataset.sat}`;
                const decision = document.createElement('div');
                decision.textContent = point.dataset.status;
                decision.className = 'fw-semibold';
                info.append(decision);
                info.hidden = false;
                const area = chart.getBoundingClientRect();
                const marker = point.getBoundingClientRect();
                const right = Math.min(area.right, document.documentElement.clientWidth);
                const bottom = Math.min(area.bottom, document.documentElement.clientHeight);
                const left = Math.min(marker.right + 8, right - info.offsetWidth - 4);
                const top = marker.top - info.offsetHeight - 8;
                info.style.left = Math.max(4, left - area.left) + 'px';
                info.style.top = Math.max(0, Math.max(area.top, 0) - area.top, Math.min(
                    top >= Math.max(area.top, 0) ? top : marker.bottom + 8,
                    bottom - info.offsetHeight - 4
                ) - area.top) + 'px';
            } else {
                info.hidden = true;
            }
        }
        const sats = points.map(point => Number(point.dataset.sat));
        const gpas = points.map(point => Number(point.dataset.gpa));
        const bounds = {
            xMin: Math.max(400, Math.floor((Math.min(...sats) - 50) / 50) * 50),
            xMax: Math.min(1600, Math.ceil((Math.max(...sats) + 50) / 50) * 50),
            yMin: Math.max(0, Math.floor((Math.min(...gpas) - 0.2) * 10) / 10),
            yMax: Math.min(5, Math.ceil((Math.max(...gpas) + 0.2) * 10) / 10),
        };
        let zoom = 1;
        let centerX = (bounds.xMin + bounds.xMax) / 2;
        let centerY = (bounds.yMin + bounds.yMax) / 2;
        function draw() {
            const currentXHalf = (bounds.xMax - bounds.xMin) / (2 * zoom);
            const currentYHalf = (bounds.yMax - bounds.yMin) / (2 * zoom);
            centerX = Math.max(400 + currentXHalf, Math.min(1600 - currentXHalf, centerX));
            centerY = Math.max(currentYHalf, Math.min(5 - currentYHalf, centerY));
            inspect(null);
            const xMid = centerX;
            const yMid = centerY;
            const xHalf = (bounds.xMax - bounds.xMin) / (2 * zoom);
            const yHalf = (bounds.yMax - bounds.yMin) / (2 * zoom);
            const xMin = xMid - xHalf, xMax = xMid + xHalf;
            const yMin = yMid - yHalf, yMax = yMid + yHalf;
            const grid = chart.querySelector('.scatter-grid');
            grid.replaceChildren();
            const ns = 'http://www.w3.org/2000/svg';
            const satSpan = xMax - xMin;
            const satStep = [10, 20, 50, 100, 200, 500].find(step => satSpan / step <= 8);
            const firstTick = Math.ceil(xMin / satStep) * satStep;
            for (let score = firstTick; score <= xMax; score += satStep) {
                const x = 50 + (score - xMin) / satSpan * 500;
                const lineX = document.createElementNS(ns, 'path');
                lineX.setAttribute('d', 'M' + x + ' 30 V230');
                lineX.setAttribute('stroke', 'currentColor');
                lineX.setAttribute('opacity', '.12');
                grid.append(lineX);
                const labelX = document.createElementNS(ns, 'text');
                labelX.setAttribute('x', x);
                labelX.setAttribute('y', '250');
                labelX.setAttribute('text-anchor', 'middle');
                labelX.setAttribute('fill', 'currentColor');
                labelX.setAttribute('font-size', '11');
                labelX.textContent = score;
                grid.append(labelX);
            }
            for (let i = 1; i < 4; i++) {
                const y = 230 - i * 50;
                const lineY = document.createElementNS(ns, 'path');
                lineY.setAttribute('d', 'M50 ' + y + ' H550');
                lineY.setAttribute('stroke', 'currentColor');
                lineY.setAttribute('opacity', '.12');
                grid.append(lineY);
                const labelY = document.createElementNS(ns, 'text');
                labelY.setAttribute('x', '5');
                labelY.setAttribute('y', y);
                labelY.setAttribute('fill', 'currentColor');
                labelY.setAttribute('font-size', '11');
                labelY.textContent = (yMin + (yMax - yMin) * i / 4).toFixed(2);
                grid.append(labelY);
            }
            chart.querySelector('.scatter-axes').setAttribute('d', 'M50 30 V230 H550');
            chart.querySelector('.scatter-y-min').textContent = yMin.toFixed(1);
            chart.querySelector('.scatter-y-max').textContent = yMax.toFixed(1);
            points.forEach((point) => {
                const x = 50 + (Number(point.dataset.sat) - xMin) / (xMax - xMin) * 500;
                const y = 230 - (Number(point.dataset.gpa) - yMin) / (yMax - yMin) * 200;
                point.setAttribute('cx', x);
                point.setAttribute('cy', y);
                point.style.display = x < 50 || x > 550 || y < 30 || y > 230 ? 'none' : '';
            });
        }
        svg.addEventListener('wheel', (event) => {
            const point = svg.createSVGPoint();
            point.x = event.clientX;
            point.y = event.clientY;
            const cursor = point.matrixTransform(svg.getScreenCTM().inverse());
            if (cursor.x < 50 || cursor.x > 550 || cursor.y < 30 || cursor.y > 230) return;
            event.preventDefault();
            const fx = Math.max(0, Math.min(1, (cursor.x - 50) / 500));
            const fy = Math.max(0, Math.min(1, (230 - cursor.y) / 200));
            const oldXHalf = (bounds.xMax - bounds.xMin) / (2 * zoom);
            const oldYHalf = (bounds.yMax - bounds.yMin) / (2 * zoom);
            const nextZoom = Math.max((bounds.xMax - bounds.xMin) / 1200, (bounds.yMax - bounds.yMin) / 5, Math.min(5, zoom * Math.exp(-event.deltaY * 0.002)));
            const newXHalf = (bounds.xMax - bounds.xMin) / (2 * nextZoom);
            const newYHalf = (bounds.yMax - bounds.yMin) / (2 * nextZoom);
            centerX += (2 * fx - 1) * (oldXHalf - newXHalf);
            centerY += (2 * fy - 1) * (oldYHalf - newYHalf);
            zoom = nextZoom;
            draw();
        }, {passive: false});
        const plot = chart.querySelector('.scatter-plot-area');
        let drag;
        plot.style.cursor = 'grab';
        svg.addEventListener('pointerdown', (event) => {
            if (event.button !== 0 || (event.target !== plot && !points.includes(event.target))) return;
            if (event.target === plot) event.preventDefault();
            drag = {id: event.pointerId, x: event.clientX, y: event.clientY, moved: false};
        });
        svg.addEventListener('pointermove', (event) => {
            if (!drag || event.pointerId !== drag.id) return;
            const dx = event.clientX - drag.x;
            const dy = event.clientY - drag.y;
            if (!drag.moved) {
                if (Math.hypot(dx, dy) < 4) return;
                drag.moved = true;
                svg.setPointerCapture(event.pointerId);
                svg.style.cursor = 'grabbing';
                plot.style.cursor = 'grabbing';
                inspect(null);
            }
            const scale = svg.getScreenCTM();
            centerX -= dx / scale.a / 500 * (bounds.xMax - bounds.xMin) / zoom;
            centerY += dy / scale.d / 200 * (bounds.yMax - bounds.yMin) / zoom;
            drag.x = event.clientX;
            drag.y = event.clientY;
            draw();
        });
        function endDrag(event) {
            if (!drag || event.pointerId !== drag.id) return;
            drag = null;
            svg.style.cursor = '';
            plot.style.cursor = 'grab';
        }
        svg.addEventListener('pointerup', endDrag);
        svg.addEventListener('pointerleave', (event) => {
            if (!drag?.moved) endDrag(event);
        });
        svg.addEventListener('pointercancel', endDrag);
        svg.addEventListener('lostpointercapture', endDrag);
        chart.querySelector('.scatter-reset').addEventListener('click', () => {
            zoom = 1;
            centerX = (bounds.xMin + bounds.xMax) / 2;
            centerY = (bounds.yMin + bounds.yMax) / 2;
            draw();
        });
        points.forEach((point) => {
            point.addEventListener('pointerenter', () => { if (!drag?.moved) inspect(point); });
            point.addEventListener('pointerleave', () => {
                if (activePoint === point && document.activeElement !== point) inspect(null);
            });
            point.addEventListener('focus', () => inspect(point));
            point.addEventListener('blur', () => { if (activePoint === point) inspect(null); });
        });
        draw();
    });
}

document.addEventListener('DOMContentLoaded', () => {
    initializeScatterCharts();
    if (window.bootstrap?.Tooltip) {
        new bootstrap.Tooltip(document.body, {selector: '[data-decision-tooltip]'});
    }
    document.querySelectorAll('form.auto-search').forEach((form) => {
        const input = form.querySelector('input[type="search"]');
        let timer;
        let controller;

        async function updateResults(page) {
            if (controller) controller.abort();
            controller = new AbortController();
            const url = new URL(form.action || window.location.href);
            const params = new URLSearchParams(new FormData(form));
            for (const [key, value] of new FormData(form)) {
                if (!value && key !== 'all') params.delete(key);
            }
            if (page) params.set('page', page);
            url.search = params.toString();
            try {
                const response = await fetch(url, {signal: controller.signal});
                if (!response.ok) return;
                const documentCopy = new DOMParser().parseFromString(await response.text(), 'text/html');
                const currentTable = document.querySelector('[data-results-content]');
                const nextTable = documentCopy.querySelector('[data-results-content]');
                if (!currentTable || !nextTable) return;
                currentTable.replaceWith(nextTable);
                initializeScatterCharts(nextTable);
                const nextCount = documentCopy.querySelector('[data-filter-count]');
                if (nextCount) form.querySelector('[data-filter-count]').replaceWith(nextCount);
                const oldPagers = document.querySelectorAll('nav[aria-label^="Results pages"]');
                const newPagers = documentCopy.querySelectorAll('nav[aria-label^="Results pages"]');
                oldPagers.forEach((pager) => pager.remove());
                if (newPagers[0]) nextTable.before(newPagers[0]);
                if (newPagers[1]) nextTable.after(newPagers[1]);

            } catch (error) {
                if (error.name !== 'AbortError') console.error('Search failed', error);
            }
        }

        input.addEventListener('input', () => {
            clearTimeout(timer);
            timer = setTimeout(updateResults, 300);
        });
        const filters = form.querySelector('.student-filters');
        if (filters) {
            const schedule = () => {
                clearTimeout(timer);
                timer = setTimeout(updateResults, 250);
            };
            const ranges = Array.from(filters.querySelectorAll('[data-score-range]'), (group) => {
                const fields = Array.from(group.querySelectorAll('input[type="hidden"]'));
                const track = group.querySelector('.score-slider');
                const handles = Array.from(track.querySelectorAll('.score-handle'));
                const floor = Number(track.dataset.floor);
                const ceiling = Number(track.dataset.ceiling);
                const step = Number(track.dataset.step);
                const span = ceiling - floor;
                const values = [Number(fields[0].value || floor), Number(fields[1].value || ceiling)];
                let drag;

                function drawRange() {
                    fields[0].value = values[0] === floor ? '' : values[0];
                    fields[1].value = values[1] === ceiling ? '' : values[1];
                    track.style.setProperty('--low', `${(values[0] - floor) / span * 100}%`);
                    track.style.setProperty('--high', `${(values[1] - floor) / span * 100}%`);
                    group.querySelector('[data-min-label]').textContent = values[0];
                    group.querySelector('[data-max-label]').textContent = values[1];
                    track.classList.toggle('score-slider-close', (values[1] - values[0]) / span < 0.18);
                    handles.forEach((handle, index) => {
                        handle.setAttribute('aria-valuemin', index === 0 ? floor : values[0]);
                        handle.setAttribute('aria-valuemax', index === 0 ? values[1] : ceiling);
                        handle.setAttribute('aria-valuenow', values[index]);
                    });
                }

                function moveBound(index, value) {
                    const snapped = Number((floor + Math.round((value - floor) / step) * step).toFixed(3));
                    const minimum = index === 0 ? floor : values[0];
                    const maximum = index === 0 ? values[1] : ceiling;
                    values[index] = Math.min(maximum, Math.max(minimum, snapped));
                    drawRange();
                }

                function pointerValue(event) {
                    const rect = track.getBoundingClientRect();
                    return floor + (event.clientX - rect.left) / rect.width * span;
                }

                track.addEventListener('pointerdown', (event) => {
                    if (event.button !== 0 || drag) return;
                    const value = pointerValue(event);
                    const handle = event.target.closest('.score-handle');
                    let index = handles.indexOf(handle);
                    if (index === -1 || values[0] === values[1]) {
                        index = value - values[0] < values[1] - value ? 0 : 1;
                    }
                    drag = {id: event.pointerId, index};
                    event.preventDefault();
                    handles[index].focus({preventScroll: true});
                    track.setPointerCapture(event.pointerId);
                    moveBound(index, value);
                });
                track.addEventListener('pointermove', (event) => {
                    if (drag?.id === event.pointerId) moveBound(drag.index, pointerValue(event));
                });
                track.addEventListener('lostpointercapture', () => {
                    drag = null;
                    schedule();
                });
                handles.forEach((handle, index) => {
                    handle.addEventListener('keydown', (event) => {
                        const keys = {
                            ArrowLeft: values[index] - step, ArrowDown: values[index] - step,
                            ArrowRight: values[index] + step, ArrowUp: values[index] + step,
                            Home: floor, End: ceiling,
                        };
                        if (!Object.hasOwn(keys, event.key)) return;
                        event.preventDefault();
                        moveBound(index, keys[event.key]);
                        schedule();
                    });
                });
                drawRange();
                return () => {
                    values[0] = floor;
                    values[1] = ceiling;
                    drawRange();
                };
            });
            filters.addEventListener('change', (event) => {
                if (event.target.matches('select, input[type="number"]') && event.target.validity.valid) {
                    schedule();
                }
            });
            filters.querySelector('[data-clear-filters]').addEventListener('click', () => {
                ranges.forEach(reset => reset());
                filters.querySelectorAll('select').forEach((field) => {
                    if (field.tomselect) field.tomselect.setValue('', true);
                    else field.value = '';
                });
                schedule();
            });
        }
        const sort = form.querySelector('input[name="sort"]');
        document.addEventListener('click', (event) => {
            const heading = event.target.closest('button[data-sort]');
            if (heading && sort) {
                sort.value = heading.dataset.sort;
                clearTimeout(timer);
                updateResults();
                return;
            }
            const link = event.target.closest('nav[aria-label^="Results pages"] a[href]');
            if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
            const page = new URL(link.href).searchParams.get('page');
            if (!page) return;
            event.preventDefault();
            clearTimeout(timer);
            updateResults(page);
        });
        form.addEventListener('submit', (event) => {
            event.preventDefault();
            clearTimeout(timer);
            updateResults();
        });
    });
});
