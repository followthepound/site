// Sends section links to the page that holds the section. The site used to be one long page, so old
// links such as index.html#representatives-pay or index.html#procurement/supplier/123 (and the search
// index's '#<section>/...' and '#go/<section>/...' links) still arrive with only a hash.
(function () {
  'use strict';
  const map = window.PAGE_MAP || {};
  function sectionOf(hash) {
    const m = /^#(?:go\/)?([\w-]+)/.exec(hash || '');
    return m ? m[1] : null;
  }
  // The URL for a '#...' link from this page: unchanged if its section is here, else the other page plus the hash.
  window.pageLink = function (hash) {
    const id = sectionOf(hash);
    if (!id || !map[id] || document.getElementById(id)) return hash;
    return map[id] + hash;
  };
  function route() {
    const target = window.pageLink(location.hash);
    if (target !== location.hash) location.replace(target);
  }
  window.addEventListener('hashchange', route);
  route();
})();
