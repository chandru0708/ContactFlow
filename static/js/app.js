(function () {
    'use strict';

    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';

    // --- Toast Helper ---
    window.showToast = function (message, type = 'success') {
        const container = document.getElementById('toastContainer');
        if (!container) return;
        const iconMap = {
            success: 'fa-circle-check',
            error: 'fa-circle-exclamation',
            warning: 'fa-triangle-exclamation',
        };
        const el = document.createElement('div');
        el.className = `toast toast-${type}`;
        el.innerHTML = `<i class="fa-solid ${iconMap[type] || iconMap.success}"></i><span>${escapeHtml(message)}</span>`;
        container.appendChild(el);
        setTimeout(() => {
            el.style.opacity = '0';
            el.style.transform = 'translateX(18px)';
            setTimeout(() => el.remove(), 220);
        }, 3200);
    };

    function escapeHtml(str) {
        return String(str ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    // --- Theme Toggle ---
    const themeToggleBtn = document.getElementById('themeToggleBtn');
    const themeIcon = document.getElementById('themeIcon');

    function applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('cm_theme', theme);
        if (themeIcon) {
            themeIcon.className = theme === 'dark' ? 'fa-solid fa-sun' : 'fa-solid fa-moon';
        }
        document.querySelectorAll('[data-set-theme]').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.setTheme === theme);
        });
    }

    applyTheme(localStorage.getItem('cm_theme') || 'light');

    themeToggleBtn?.addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme');
        applyTheme(current === 'dark' ? 'light' : 'dark');
    });

    document.querySelectorAll('[data-set-theme]').forEach(btn => {
        btn.addEventListener('click', () => applyTheme(btn.dataset.setTheme));
    });

    // --- Sidebar Collapse & Mobile Drawer ---
    const appLayout = document.getElementById('appLayout');
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebarOverlay');
    const collapseBtn = document.getElementById('sidebarCollapseBtn');
    const mobileMenuBtn = document.getElementById('mobileMenuBtn');

    if (localStorage.getItem('cm_sidebar') === 'collapsed' && window.innerWidth > 768) {
        appLayout?.classList.add('sidebar-collapsed');
    }

    collapseBtn?.addEventListener('click', () => {
        if (window.innerWidth <= 768) {
            sidebar?.classList.remove('mobile-open');
            overlay?.classList.remove('open');
            return;
        }
        appLayout?.classList.toggle('sidebar-collapsed');
        const collapsed = appLayout?.classList.contains('sidebar-collapsed');
        localStorage.setItem('cm_sidebar', collapsed ? 'collapsed' : 'expanded');
    });

    mobileMenuBtn?.addEventListener('click', () => {
        sidebar?.classList.add('mobile-open');
        overlay?.classList.add('open');
    });

    overlay?.addEventListener('click', () => {
        sidebar?.classList.remove('mobile-open');
        overlay?.classList.remove('open');
    });

    // --- Modal Helpers ---
    function openModal(id) {
        const el = document.getElementById(id);
        if (!el) return;
        el.classList.add('open');
        el.setAttribute('aria-hidden', 'false');
    }

    function closeModal(id) {
        const el = document.getElementById(id);
        if (!el) return;
        el.classList.remove('open');
        el.setAttribute('aria-hidden', 'true');
    }

    document.querySelectorAll('[data-close-modal]').forEach(btn => {
        btn.addEventListener('click', () => closeModal(btn.dataset.closeModal));
    });

    document.querySelectorAll('.modal-backdrop').forEach(backdrop => {
        backdrop.addEventListener('click', e => {
            if (e.target === backdrop) closeModal(backdrop.id);
        });
    });

    document.addEventListener('keydown', e => {
        if (e.key === 'Escape') {
            document.querySelectorAll('.modal-backdrop.open').forEach(m => closeModal(m.id));
        }
    });

    // --- Add / Edit Contact Modal ---
    const contactForm = document.getElementById('contactForm');
    const modalTitle = document.getElementById('contactModalTitle');
    const formErrorBox = document.getElementById('formErrorBox');

    window.openAddContactModal = function (defaultCategory = 'Family') {
        if (!contactForm) return;
        contactForm.reset();
        contactForm.action = '/contacts/add';
        document.getElementById('contactIdField').value = '';
        document.getElementById('category').value = defaultCategory;
        if (modalTitle) modalTitle.innerHTML = '<i class="fa-solid fa-user-plus"></i> Add New Contact';
        if (formErrorBox) formErrorBox.style.display = 'none';
        openModal('contactModal');
        setTimeout(() => document.getElementById('fullName')?.focus(), 80);
    };

    window.openEditContactModal = function (contact) {
        if (!contactForm || !contact) return;
        contactForm.reset();
        contactForm.action = `/contacts/update/${contact.id}`;
        document.getElementById('contactIdField').value = contact.id;
        document.getElementById('fullName').value = contact.full_name || '';
        document.getElementById('phone').value = contact.phone || '';
        document.getElementById('email').value = contact.email || '';
        document.getElementById('category').value = contact.category || 'Other';
        document.getElementById('company').value = contact.company || '';
        document.getElementById('jobTitle').value = contact.job_title || '';
        document.getElementById('address').value = contact.address || '';
        document.getElementById('notes').value = contact.notes || '';
        document.getElementById('isFavourite').checked = !!contact.is_favourite;
        if (modalTitle) modalTitle.innerHTML = '<i class="fa-solid fa-pen"></i> Edit Contact';
        if (formErrorBox) formErrorBox.style.display = 'none';
        openModal('contactModal');
    };

    document.getElementById('openAddModalBtn')?.addEventListener('click', () => openAddContactModal());

    // Client-side validation before submit
    contactForm?.addEventListener('submit', e => {
        const name = document.getElementById('fullName').value.trim();
        const phone = document.getElementById('phone').value.trim();
        const email = document.getElementById('email').value.trim();
        const errs = [];

        if (name.length < 2) errs.push('Full name must be at least 2 characters.');
        const cleanPhone = phone.replace(/[\s\-()]/g, '');
        if (!/^\+?\d{7,15}$/.test(cleanPhone)) {
            errs.push('Enter a valid phone number (10-digit Indian mobile or international format).');
        }
        if (email && !/^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$/.test(email)) {
            errs.push('Please enter a valid email address.');
        }

        if (errs.length > 0) {
            e.preventDefault();
            formErrorBox.innerHTML = errs.map(escapeHtml).join('<br>');
            formErrorBox.style.display = 'block';
        }
    });

    // --- Delete Modal ---
    window.openDeleteModal = function (contactId, name) {
        const form = document.getElementById('deleteForm');
        const nameEl = document.getElementById('deleteContactName');
        if (form) form.action = `/contacts/delete/${contactId}`;
        if (nameEl) nameEl.textContent = name;
        openModal('deleteModal');
    };

    // --- Dynamic Stat Update ---
    function updateStatsUI(stats) {
        if (!stats) return;
        document.querySelectorAll('[data-stat]').forEach(el => {
            const key = el.dataset.stat;
            if (stats[key] !== undefined) el.textContent = stats[key];
        });
    }

    // --- Favourite Toggle (AJAX) ---
    document.addEventListener('click', async e => {
        const btn = e.target.closest('[data-fav-id]');
        if (!btn) return;
        e.preventDefault();
        const id = btn.dataset.favId;
        try {
            const res = await fetch(`/contacts/favourite/${id}`, {
                method: 'POST',
                headers: {
                    'X-CSRF-Token': csrfToken,
                    'X-Requested-With': 'XMLHttpRequest',
                    'Accept': 'application/json',
                },
            });
            const data = await res.json();
            if (data.ok) {
                const isFav = data.is_favourite;
                document.querySelectorAll(`[data-fav-id="${id}"]`).forEach(b => {
                    b.classList.toggle('active', isFav);
                    const icon = b.querySelector('i');
                    if (icon) icon.className = isFav ? 'fa-solid fa-heart' : 'fa-regular fa-heart';
                    const span = b.querySelector('span');
                    if (span) span.textContent = isFav ? 'Favourited' : 'Favourite';
                });
                updateStatsUI(data.statistics);
                showToast(isFav ? 'Added to favourites' : 'Removed from favourites', 'success');
            } else {
                showToast(data.error || 'Could not update favourite status.', 'error');
            }
        } catch {
            showToast('Network error while updating favourite.', 'error');
        }
    });

    // --- View Toggle (Card / Table) ---
    const cardViewBtn = document.getElementById('cardViewBtn');
    const tableViewBtn = document.getElementById('tableViewBtn');
    const cardView = document.getElementById('contactsCardView');
    const tableView = document.getElementById('contactsTableView');

    function setView(mode) {
        if (!cardView || !tableView) return;
        const isTable = mode === 'table';
        cardView.style.display = isTable ? 'none' : 'grid';
        tableView.style.display = isTable ? 'block' : 'none';
        cardViewBtn?.classList.toggle('active', !isTable);
        tableViewBtn?.classList.toggle('active', isTable);
        localStorage.setItem('cm_view_mode', mode);
    }

    if (cardView && tableView) {
        setView(localStorage.getItem('cm_view_mode') || 'card');
        cardViewBtn?.addEventListener('click', () => setView('card'));
        tableViewBtn?.addEventListener('click', () => setView('table'));
    }

    // --- Live Filter on Contacts Page ---
    const liveFilterInput = document.getElementById('liveFilterInput');
    const resultCount = document.getElementById('resultCount');
    const noFilterMatches = document.getElementById('noFilterMatches');

    liveFilterInput?.addEventListener('input', () => {
        const q = liveFilterInput.value.trim().toLowerCase();
        const cards = document.querySelectorAll('#contactsCardView .contact-card');
        const rows = document.querySelectorAll('#contactsTableView tbody tr');
        let visible = 0;

        cards.forEach(card => {
            const match = !q || (card.dataset.search || '').includes(q);
            card.style.display = match ? '' : 'none';
            if (match) visible++;
        });
        rows.forEach(row => {
            const match = !q || (row.dataset.search || '').includes(q);
            row.style.display = match ? '' : 'none';
        });

        if (resultCount) {
            resultCount.textContent = `${visible} contact${visible !== 1 ? 's' : ''}`;
        }
        if (noFilterMatches) {
            noFilterMatches.style.display = visible === 0 ? 'flex' : 'none';
        }
    });

    // --- Global Header Live Search ---
    const globalSearchInput = document.getElementById('globalSearchInput');
    const searchDropdown = document.getElementById('searchDropdown');
    let searchTimer = null;

    globalSearchInput?.addEventListener('input', () => {
        const q = globalSearchInput.value.trim();
        clearTimeout(searchTimer);
        if (!q) {
            searchDropdown?.classList.remove('open');
            return;
        }
        searchTimer = setTimeout(async () => {
            try {
                const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
                const data = await res.json();
                if (!searchDropdown) return;
                if (!data.contacts || data.contacts.length === 0) {
                    searchDropdown.innerHTML = `<div class="search-empty">No contacts found for "${escapeHtml(q)}"</div>`;
                } else {
                    searchDropdown.innerHTML = data.contacts.slice(0, 6).map(c => {
                        const initials = (c.full_name || '?').split(' ').map(p => p[0]).slice(0, 2).join('').toUpperCase();
                        return `
                            <a href="/contacts/${c.id}" class="search-result-item">
                                <div class="avatar-xs cat-bg-${escapeHtml(c.category.toLowerCase())}">${escapeHtml(initials)}</div>
                                <div class="compact-meta">
                                    <strong>${escapeHtml(c.full_name)}</strong>
                                    <span>${escapeHtml(c.phone)}${c.email ? ' · ' + escapeHtml(c.email) : ''}</span>
                                </div>
                                <span class="badge badge-${escapeHtml(c.category.toLowerCase())}">${escapeHtml(c.category)}</span>
                            </a>
                        `;
                    }).join('');
                }
                searchDropdown.classList.add('open');
            } catch {
                // Ignore transient search errors
            }
        }, 180);
    });

    document.addEventListener('click', e => {
        if (!e.target.closest('.topbar-search')) {
            searchDropdown?.classList.remove('open');
        }
    });

    // Auto-dismiss flash toasts
    setTimeout(() => {
        document.querySelectorAll('.flash-toast').forEach(el => {
            el.style.opacity = '0';
            setTimeout(() => el.remove(), 250);
        });
    }, 4500);
})();

