(function () {
  function initDataTable(selector, defaultOrder) {
    if (!window.jQuery || !jQuery.fn.DataTable) return;
    const table = $(selector);
    if (!table.length) return;
    table.DataTable({
      paging: true,
      searching: true,
      ordering: true,
      info: true,
      pageLength: 10,
      order: [defaultOrder],
      lengthChange: false,
    });
  }

  function bindClientSelectionForm() {
    const form = document.getElementById("client-select-form");
    if (!form) return;

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      const client = document.getElementById("clientSelect")?.value;
      const range = document.getElementById("rangeSelect")?.value || "24h";
      const limit = document.getElementById("limitSelect")?.value || "25";

      if (!client) return;

      const target = `/clients/${encodeURIComponent(client)}?range=${encodeURIComponent(range)}&limit=${encodeURIComponent(limit)}`;
      window.location.assign(target);
    });
  }

  function bindClientLinks() {
    document.querySelectorAll(".client-link[data-client]").forEach(function (link) {
      link.addEventListener("click", function (event) {
        event.preventDefault();
        const client = link.getAttribute("data-client");
        const range = document.getElementById("rangeSelect")?.value || "24h";
        const limit = document.getElementById("limitSelect")?.value || "25";
        if (!client) return;
        const target = `/clients/${encodeURIComponent(client)}?range=${encodeURIComponent(range)}&limit=${encodeURIComponent(limit)}`;
        window.location.assign(target);
      });
    });
  }

  function domainTargetFromInputs(domain) {
    const range = document.getElementById("domainRangeSelect")?.value || "24h";
    const limit = document.getElementById("domainLimitSelect")?.value || "25";
    return `/domains/${encodeURIComponent(domain)}?range=${encodeURIComponent(range)}&limit=${encodeURIComponent(limit)}`;
  }

  function bindDomainSelectionForm() {
    const form = document.getElementById("domain-select-form");
    if (!form) return;

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      const domain = document.getElementById("domainInput")?.value?.trim();
      if (!domain) return;
      window.location.assign(domainTargetFromInputs(domain));
    });
  }

  function bindDomainLinks() {
    document.querySelectorAll(".domain-link[data-domain]").forEach(function (link) {
      link.addEventListener("click", function (event) {
        event.preventDefault();
        const domain = link.getAttribute("data-domain");
        if (!domain) return;
        window.location.assign(domainTargetFromInputs(domain));
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initDataTable("#clients-table", [1, "desc"]);
    initDataTable("#domains-table", [1, "desc"]);
    initDataTable("#domain-client-table", [1, "desc"]);
    initDataTable(".domain-table", [1, "desc"]);
    bindClientSelectionForm();
    bindClientLinks();
    bindDomainSelectionForm();
    bindDomainLinks();
  });
})();
