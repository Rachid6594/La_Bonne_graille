/*
 * Petits effets communs à toutes les pages du site : ombre de la barre de navigation au défilement
 * et apparition douce des blocs (classe .reveal). Sans JavaScript, tout reste visible.
 */
(function () {
  var header = document.querySelector('[data-header]');
  if (header) {
    var onScroll = function () {
      header.classList.toggle('is-scrolled', window.scrollY > 8);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  var items = document.querySelectorAll('.reveal');
  var reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced || !('IntersectionObserver' in window)) {
    items.forEach(function (item) { item.classList.add('is-visible'); });
    return;
  }
  var observer = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (!entry.isIntersecting) return;
      entry.target.classList.add('is-visible');
      observer.unobserve(entry.target);
    });
  }, { rootMargin: '0px 0px -8% 0px' });
  items.forEach(function (item, index) {
    // Décalage léger entre éléments voisins d'une même liste.
    item.style.setProperty('--reveal-delay', Math.min(index % 8, 7) * 45 + 'ms');
    observer.observe(item);
  });
})();
