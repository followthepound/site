// Top menu: each of the four main items opens its list of pages.
// Mouse: hovering opens it (CSS). Touch and keyboard: the button toggles it; Escape, a click
// elsewhere or moving focus away closes it; ArrowDown/ArrowUp move through the open list.
(function () {
  const items = [...document.querySelectorAll('.topnav .menu-item')];
  if (!items.length) return;
  const hoverable = window.matchMedia('(hover: hover) and (pointer: fine)');
  const parts = (item) => ({ button: item.querySelector('.menu-button'), links: [...item.querySelectorAll('.submenu a')] });

  function setOpen(item, open) {
    item.classList.toggle('open', open);
    parts(item).button.setAttribute('aria-expanded', String(open));
  }
  function closeAll(except) { items.forEach((it) => it !== except && setOpen(it, false)); }

  items.forEach((item) => {
    const { button, links } = parts(item);
    button.addEventListener('click', () => {
      const open = !item.classList.contains('open');
      closeAll(item);
      setOpen(item, open);
    });
    // keep aria-expanded truthful when the mouse opens a menu
    item.addEventListener('mouseenter', () => { if (hoverable.matches) { closeAll(item); setOpen(item, true); } });
    item.addEventListener('mouseleave', () => { if (hoverable.matches && !item.contains(document.activeElement)) setOpen(item, false); });
    item.addEventListener('focusout', (e) => { if (!item.contains(e.relatedTarget)) setOpen(item, false); });
    item.addEventListener('keydown', (e) => {
      const i = links.indexOf(document.activeElement);
      if (e.key === 'Escape' && item.classList.contains('open')) {
        setOpen(item, false); button.focus(); e.preventDefault();
      } else if (e.key === 'ArrowDown') {
        closeAll(item); setOpen(item, true);
        links[i < 0 ? 0 : Math.min(i + 1, links.length - 1)].focus(); e.preventDefault();
      } else if (e.key === 'ArrowUp' && i >= 0) {
        (i === 0 ? button : links[i - 1]).focus(); e.preventDefault();
      }
    });
  });
  document.addEventListener('click', (e) => { if (!e.target.closest('.topnav')) closeAll(); });
})();
