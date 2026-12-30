// All taxonomy links remain available without JavaScript.
(() => {
  const normalize = (value) => value.normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLocaleLowerCase()
    .replace(/[\s_-]+/g, "");

  for (const index of document.querySelectorAll("[data-topic-index]")) {
    const filter = index.querySelector("[data-topic-filter]");
    const query = index.querySelector("[data-topic-query]");
    const popular = index.querySelector("[data-topic-popular]");
    const alphabet = index.querySelector("[data-topic-alphabet]");
    const directory = index.querySelector("[data-topic-directory]");
    const status = index.querySelector("[data-topic-status]");
    const empty = index.querySelector("[data-topic-empty]");
    const groups = [...index.querySelectorAll("[data-topic-group]")];
    const entries = groups.map(group => ({
      group,
      items: [...group.querySelectorAll("[data-topic-item]")].map(item => ({
        item,
        name: normalize(item.dataset.topicName)
      }))
    }));
    const total = entries.reduce((sum, entry) => sum + entry.items.length, 0);
    const initialStatus = status.textContent;

    const update = () => {
      const term = normalize(query.value.trim());
      let count = 0;
      for (const { group, items } of entries) {
        let matches = 0;
        for (const { item, name } of items) {
          const match = name.includes(term);
          item.hidden = !match;
          if (match) matches++;
        }
        group.hidden = matches === 0;
        count += matches;
      }
      if (term) directory.open = true;
      if (popular) popular.hidden = !!term;
      alphabet.hidden = !!term;
      empty.hidden = count !== 0;
      status.textContent = term
        ? index.dataset.resultTemplate.replace("{count}", count).replace("{total}", total)
        : initialStatus;
    };

    query.addEventListener("input", update);
    query.addEventListener("keydown", event => {
      if (event.key === "Escape" && query.value) {
        event.preventDefault();
        event.stopPropagation();
        query.value = "";
        update();
      }
    });
    // Start with a compact directory on phones. Native disclosure works even
    // without JS, and an incoming letter anchor must remain reachable.
    if (window.matchMedia("(max-width: 639px)").matches &&
        !location.hash.startsWith("#topic-index-")) directory.open = false;
    filter.hidden = false;
    update();
  }
})();
