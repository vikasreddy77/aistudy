/* Settings - profile, password, appearance, system info */
(function () {
  'use strict';

  window.ViewsSettings = {
    async render(el, app) {
      const user = Api.user || {};
      const sys = app.system || {};
      el.innerHTML = `
        <div class="fade-enter mx-auto max-w-3xl space-y-4">
          <div class="card p-5">
            <h3 class="mb-4 text-sm font-semibold">Profile</h3>
            <div class="grid gap-3 sm:grid-cols-2">
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Email</label>
                <input type="text" value="${UI.esc(user.email || '')}" disabled class="w-full rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-800" />
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Username</label>
                <input type="text" value="${UI.esc(user.username || '')}" disabled class="w-full rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-800" />
              </div>
              <div class="sm:col-span-2">
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Full name</label>
                <input id="set-fullname" type="text" value="${UI.esc(user.full_name || '')}" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
              </div>
            </div>
            <button id="set-save-profile" class="mt-3 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700">Save profile</button>
          </div>

          <div class="card p-5">
            <h3 class="mb-4 text-sm font-semibold">Change password</h3>
            <div class="grid gap-3 sm:grid-cols-2">
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">New password</label>
                <input id="set-pw1" type="password" minlength="6" autocomplete="new-password" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Confirm password</label>
                <input id="set-pw2" type="password" minlength="6" autocomplete="new-password" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
              </div>
            </div>
            <button id="set-save-pw" class="mt-3 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium dark:border-slate-700">Update password</button>
          </div>

          <div class="card p-5">
            <h3 class="mb-4 text-sm font-semibold">Appearance</h3>
            <div class="flex items-center justify-between">
              <div><p class="text-sm">Dark mode</p><p class="text-xs text-slate-400">Switch between light and dark themes.</p></div>
              <label class="relative inline-flex cursor-pointer items-center">
                <input type="checkbox" id="set-dark" class="peer sr-only" ${document.documentElement.classList.contains('dark') ? 'checked' : ''} />
                <span class="h-6 w-11 rounded-full bg-slate-300 transition peer-checked:bg-brand-600 dark:bg-slate-700"></span>
                <span class="absolute left-0.5 h-5 w-5 rounded-full bg-white transition peer-checked:translate-x-5"></span>
              </label>
            </div>
          </div>

          <div class="card p-5">
            <h3 class="mb-4 text-sm font-semibold">System information</h3>
            <div class="space-y-2 text-sm">
              ${row('AI status', sys.ai_enabled ? `<span class="tag bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300">Enabled</span>` : `<span class="tag bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300">Not configured</span>`)}
              ${row('Groq model', sys.groq_model || (sys.ai_enabled ? '—' : 'Set GROQ_API_KEY in .env'))}
              ${row('Embedding model', sys.embedding_model || '—')}
              ${row('Max upload size', sys.max_upload_mb ? sys.max_upload_mb + ' MB' : '—')}
              ${row('OCR', sys.ocr_enabled ? 'Enabled (Tesseract)' : 'Disabled')}
            </div>
            ${!sys.ai_enabled ? `<p class="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-700 dark:bg-amber-950/40 dark:text-amber-300">AI features (chat, notes, quizzes, flashcards, diagrams) require a Groq API key. Add <code>GROQ_API_KEY=...</code> to your <code>.env</code> file and restart the server. Syllabus matching works without a key.</p>` : ''}
          </div>

          <div class="card p-5">
            <div class="flex items-center justify-between">
              <div><p class="text-sm font-medium">Sign out</p><p class="text-xs text-slate-400">End your session on this device.</p></div>
              <button id="set-logout" class="rounded-lg border border-red-300 px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50 dark:border-red-800 dark:hover:bg-red-950/40">Sign out</button>
            </div>
          </div>
        </div>`;

      function row(label, value) {
        return `<div class="flex items-center justify-between border-b border-slate-100 py-2 dark:border-slate-800"><span class="text-slate-400">${label}</span><span class="font-medium">${value}</span></div>`;
      }

      document.getElementById('set-dark').onchange = () => UI.toggleTheme();

      document.getElementById('set-save-profile').onclick = async () => {
        const btn = document.getElementById('set-save-profile');
        btn.disabled = true;
        try {
          const updated = await Api.updateMe({ full_name: document.getElementById('set-fullname').value.trim() || null });
          Api.updateUser(updated);
          app.renderUser();
          UI.toast('Profile updated.', 'success');
        } catch (err) { app.handleError(err); } finally { btn.disabled = false; }
      };

      document.getElementById('set-save-pw').onclick = async () => {
        const pw1 = document.getElementById('set-pw1').value;
        const pw2 = document.getElementById('set-pw2').value;
        if (pw1.length < 6) { UI.toast('Password must be at least 6 characters.', 'warning'); return; }
        if (pw1 !== pw2) { UI.toast('Passwords do not match.', 'warning'); return; }
        const btn = document.getElementById('set-save-pw');
        btn.disabled = true;
        try {
          await Api.updateMe({ password: pw1 });
          document.getElementById('set-pw1').value = '';
          document.getElementById('set-pw2').value = '';
          UI.toast('Password updated.', 'success');
        } catch (err) { app.handleError(err); } finally { btn.disabled = false; }
      };

      document.getElementById('set-logout').onclick = () => {
        Api.clear();
        UI.toast('Signed out.', 'info');
        app.showAuth();
      };
    },
  };
})();
