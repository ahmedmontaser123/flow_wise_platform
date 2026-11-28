import { api } from "./api.js";

const MIN_QUERY_LENGTH = 2;
const MAX_SUGGESTIONS = 10;
const DEBOUNCE_MS = 220;
let nextListId = 0;

export function initSkillsAutocomplete(input, { onAdd }) {
  if (!input || typeof onAdd !== "function") {
    throw new TypeError("Skills autocomplete requires an input and an onAdd callback.");
  }

  const wrapper = document.createElement("div");
  wrapper.className = "skills-autocomplete";
  input.parentElement.insertBefore(wrapper, input);
  wrapper.append(input);

  const list = document.createElement("div");
  list.className = "skills-suggestion-list";
  list.id = `skills-suggestions-${nextListId++}`;
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-live", "polite");
  list.hidden = true;
  wrapper.append(list);

  input.setAttribute("aria-autocomplete", "list");
  input.setAttribute("aria-controls", list.id);
  input.setAttribute("aria-expanded", "false");

  let timer = null;
  let requestId = 0;
  let suggestions = [];
  let activeIndex = -1;

  function closeList() {
    list.hidden = true;
    list.replaceChildren();
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    suggestions = [];
    activeIndex = -1;
  }

  function showMessage(message) {
    list.replaceChildren();
    suggestions = [];
    activeIndex = -1;
    const item = document.createElement("div");
    item.className = "skills-suggestion-message";
    item.setAttribute("role", "option");
    item.setAttribute("aria-selected", "false");
    item.setAttribute("aria-disabled", "true");
    item.textContent = message;
    list.append(item);
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
    input.removeAttribute("aria-activedescendant");
    input.removeAttribute("aria-activedescendant");
  }

  function setActiveOption(index) {
    activeIndex = index;
    const options = list.querySelectorAll('[role="option"]');
    options.forEach((option, optionIndex) => {
      const selected = optionIndex === activeIndex;
      option.setAttribute("aria-selected", String(selected));
      if (selected) {
        input.setAttribute("aria-activedescendant", option.id);
        option.scrollIntoView({ block: "nearest" });
      }
    });
  }

  function selectSkill(skill) {
    onAdd(skill);
    input.value = "";
    closeList();
    input.focus();
  }

  function showSuggestions(items) {
    suggestions = items;
    activeIndex = -1;
    list.replaceChildren();

    for (const [index, skill] of suggestions.entries()) {
      const option = document.createElement("button");
      option.type = "button";
      option.className = "skills-suggestion-option";
      option.id = `${list.id}-option-${index}`;
      option.setAttribute("role", "option");
      option.setAttribute("aria-selected", "false");
      option.textContent = skill;
      option.addEventListener("pointerdown", (event) => event.preventDefault());
      option.addEventListener("click", () => selectSkill(skill));
      list.append(option);
    }

    list.hidden = suggestions.length === 0;
    input.setAttribute("aria-expanded", String(!list.hidden));
    input.removeAttribute("aria-activedescendant");
  }

  input.addEventListener("input", () => {
    const currentRequestId = ++requestId;
    const query = input.value.trim();
    window.clearTimeout(timer);

    if (query.length < MIN_QUERY_LENGTH) {
      closeList();
      return;
    }

    showMessage("Searching skills...");
    timer = window.setTimeout(async () => {
      try {
        const results = await api.get(
          `/api/skills/search?q=${encodeURIComponent(query)}&limit=${MAX_SUGGESTIONS}`,
          { auth: false },
        );
        if (
          currentRequestId !== requestId
          || input.value.trim() !== query
          || document.activeElement !== input
        ) return;

        if (!Array.isArray(results) || results.some((skill) => typeof skill !== "string" || !skill.trim())) {
          showMessage("Suggestions returned an invalid response. Press Enter to add a custom skill.");
          return;
        }
        const items = results;
        if (items.length) {
          showSuggestions(items);
        } else {
          showMessage("No catalog matches. Press Enter to add a custom skill.");
        }
      } catch {
        if (currentRequestId !== requestId || document.activeElement !== input) return;
        showMessage("Suggestions are unavailable. Press Enter to add a custom skill.");
      }
    }, DEBOUNCE_MS);
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown" && suggestions.length) {
      event.preventDefault();
      setActiveOption((activeIndex + 1) % suggestions.length);
      return;
    }
    if (event.key === "ArrowUp" && suggestions.length) {
      event.preventDefault();
      setActiveOption(activeIndex <= 0 ? suggestions.length - 1 : activeIndex - 1);
      return;
    }
    if (event.key === "Escape") {
      requestId += 1;
      window.clearTimeout(timer);
      closeList();
      return;
    }
    if (event.key !== "Enter") return;

    event.preventDefault();
    event.stopPropagation();
    const skill = activeIndex >= 0 ? suggestions[activeIndex] : input.value;
    if (skill.trim()) selectSkill(skill);
  });

  input.addEventListener("blur", () => {
    window.setTimeout(() => {
      if (!wrapper.contains(document.activeElement)) {
        requestId += 1;
        window.clearTimeout(timer);
        closeList();
      }
    }, 100);
  });
}
