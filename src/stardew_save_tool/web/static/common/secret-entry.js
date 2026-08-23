(() => {
  'use strict';

  document.querySelectorAll('[data-agent-entry]').forEach(entry => {
    let lastActivation = 0;
    let resetTimer = 0;
    let opening = false;

    const openAgent = () => {
      if (opening) return;
      opening = true;
      window.location.assign('/_valley-agent');
    };

    const armOrOpen = event => {
      const now = performance.now();
      const repeated = event.detail > 1 || (lastActivation && now - lastActivation < 650);
      window.clearTimeout(resetTimer);
      if (repeated) {
        openAgent();
        return;
      }
      lastActivation = now;
      entry.classList.add('armed');
      resetTimer = window.setTimeout(() => {
        lastActivation = 0;
        entry.classList.remove('armed');
      }, 650);
    };

    entry.addEventListener('click', armOrOpen);
    entry.addEventListener('dblclick', event => {
      event.preventDefault();
      openAgent();
    });
  });
})();
