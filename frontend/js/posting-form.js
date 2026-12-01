const EMPLOYMENT_TYPES = ["Full-time", "Part-time", "Contract", "Intern", "Freelance"];
export const EXPERIENCE_LEVELS = ["Entry Level", "Mid Level", "Senior Level", "Director Level", "Executive Level"];

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function renderSelect(name, label, options, selected, required = false) {
  const choices = options.map(({ value, label: optionLabel }) =>
    `<option value="${escapeHtml(value)}" ${String(value) === String(selected ?? "") ? "selected" : ""}>${escapeHtml(optionLabel)}</option>`
  ).join("");
  return `<label class="field"><span>${escapeHtml(label)}${required ? " <b>*</b>" : ""}</span>
    <select name="${escapeHtml(name)}" ${required ? "required" : ""}>${choices}</select></label>`;
}

function renderEducationEntry(entry = {}) {
  const degree = Array.isArray(entry.degree) ? entry.degree : ["", true];
  const fields = Array.isArray(entry.field_of_study) && entry.field_of_study.length
    ? entry.field_of_study.map((field) => Array.isArray(field) ? field[0] : field)
    : [""];
  const fieldInputs = fields.map((field) => `<div class="repeat-input-row" data-field-study>
    <input type="text" data-field-study-value value="${escapeHtml(field)}" required maxlength="120" placeholder="e.g. Computer Science">
    <button type="button" class="button button-quiet button-icon" data-action="remove-field-study" aria-label="Remove field of study">×</button>
  </div>`).join("");
  return `<div class="repeat-item education-entry" data-education-entry>
    <div class="repeat-item-head"><strong>Education requirement</strong>
      <button type="button" class="button button-quiet button-icon" data-action="remove-education" aria-label="Remove education requirement">×</button></div>
    <div class="form-grid">
      <label class="field"><span>Degree</span><input type="text" data-degree-name value="${escapeHtml(degree[0])}" required maxlength="120" placeholder="e.g. Bachelor's"></label>
      ${renderSelect("degree_priority", "Degree priority", [
        { value: "true", label: "Required" },
        { value: "false", label: "Preferred" },
      ], degree[1] !== false)}
      <div class="field field-span">
        <div class="repeat-list-head"><span>Accepted fields of study</span>
          <button type="button" class="button button-secondary button-small" data-action="add-field-study">Add field</button></div>
        <div class="repeat-list" data-field-study-list>${fieldInputs}</div>
      </div>
    </div>
  </div>`;
}

function renderSkillEntry(skill = ["", true]) {
  const name = Array.isArray(skill) ? skill[0] : "";
  return "";
}

function fieldValue(form, name) {
  return form.elements.namedItem(name)?.value ?? "";
}

function collectEducation(form) {
  return [...form.querySelectorAll("[data-education-entry]")].map((entry) => {
    const degree = entry.querySelector("[data-degree-name]").value.trim();
    const fields = [...entry.querySelectorAll("[data-field-study-value]")]
      .map((input) => input.value.trim());
    if (!degree) throw new Error("Enter a degree for each education requirement.");
    return [
      [degree, entry.querySelector('[name="degree_priority"]').value === "true"],
      fields.filter(Boolean).map((field) => [field, true]),
    ];
  }).map(([degree, fieldOfStudy]) => ({
    degree,
    field_of_study: fieldOfStudy,
  }));
}

function collectSkills(form) {
  const normalized = [];
  for (const kind of ["required", "preferred"]) {
    const seen = new Set();
    for (const chip of form.querySelectorAll(`.${kind}-skill-chip`)) {
      const name = (chip.dataset.skillName || "").trim();
      if (!name) continue;
      const key = name.toLocaleLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      normalized.push([name, kind === "required"]);
    }
  }
  return normalized;
}

export function renderPostingForm(job, titles, jobId = null) {
  const schema = job.schema_definition && typeof job.schema_definition === "object"
    ? job.schema_definition
    : {};
  const experience = schema.experience_years && typeof schema.experience_years === "object"
    ? schema.experience_years
    : {};
  const titleOptions = [
    { value: "", label: "Select a job title category" },
    ...titles.map((title) => ({ value: title.id, label: title.name })),
  ];
  const employmentOptions = [
    { value: "", label: "Select employment type" },
    ...EMPLOYMENT_TYPES.map((value) => ({ value, label: value })),
  ];
  const experienceOptions = [
    { value: "", label: "Select experience level" },
    ...EXPERIENCE_LEVELS.map((value) => ({ value, label: value })),
  ];
  const education = Array.isArray(schema.education) ? schema.education : [];
  const skills = Array.isArray(schema.skills) ? schema.skills : [];
  const requiredSkills = skills.filter((skill) => Array.isArray(skill) && skill[1] === true).map((skill) => skill[0]);
  const preferredSkills = skills.filter((skill) => Array.isArray(skill) && skill[1] === false).map((skill) => skill[0]);
  const formType = jobId ? `edit-posting:${jobId}` : "create-posting";
  const hasExistingRequirements = job.schema_definition != null || job.weight != null;

  return `<form data-form="${formType}" data-has-requirements="${hasExistingRequirements}" class="form-grid modal-form posting-form">
    <fieldset class="posting-section">
      <legend>Job details</legend>
      <div class="form-grid">
        ${renderSelect("job_title_id", "Job title category", titleOptions, job.job_title_id, true)}
        <label class="field"><span>Job title <b>*</b></span><input name="title" type="text" value="${escapeHtml(job.title)}" required minlength="2" maxlength="255"></label>
        <label class="field field-span"><span>Job description <b>*</b></span><textarea name="description" required minlength="10" rows="5">${escapeHtml(job.description)}</textarea></label>
        <label class="field"><span>Location</span><input name="location" type="text" value="${escapeHtml(job.location)}" maxlength="255"></label>
        ${renderSelect("location_priority", "Location priority", [
          { value: "true", label: "Required" },
          { value: "false", label: "Preferred" },
        ], schema.location_required !== false)}
        ${renderSelect("employment_type", "Employment type", employmentOptions, job.employment_type, true)}
        ${renderSelect("experience_level", "Experience level", experienceOptions, job.experience_level)}
      </div>
    </fieldset>
    <fieldset class="posting-section">
      <legend>Role responsibilities and requirements</legend>
      <div class="form-grid">
        <label class="field field-span"><span>Job responsibilities</span><textarea name="responsibilities" rows="4" placeholder="Describe the role's responsibilities">${escapeHtml(schema.responsibilities)}</textarea></label>
        <label class="field field-span"><span>Additional requirements</span><textarea name="requirements" rows="4" placeholder="Describe other qualifications or requirements">${escapeHtml(schema.requirements)}</textarea></label>
      </div>
    </fieldset>
    <fieldset class="posting-section">
      <legend>Experience</legend>
      <p class="field-hint">Set whether the experience level is required or preferred.</p>
      <div class="form-grid">
        ${renderSelect("experience_priority", "Experience priority", [
          { value: "true", label: "Required" },
          { value: "false", label: "Preferred" },
        ], schema.experience_level_required !== false)}
      </div>
    </fieldset>
    <fieldset class="posting-section">
      <legend>Education</legend>
      <div class="repeat-list" id="education-list">${education.map(renderEducationEntry).join("")}</div>
      <p class="field-hint" id="education-empty" ${education.length ? "hidden" : ""}>No education requirements added.</p>
      <button type="button" class="button button-secondary button-small" data-action="add-education">Add education requirement</button>
    </fieldset>
    <fieldset class="posting-section">
      <legend>Skills</legend>
      <div class="form-grid skill-tag-grid">
        <div class="field skill-tag-field">
          <span>Required skills</span>
          <div class="skill-tags" id="required-skills">${requiredSkills.map((name) => `<span class="skill-chip required-skill-chip" data-skill-name="${escapeHtml(name)}"><span>${escapeHtml(name)}</span><button type="button" data-action="remove-required-skill" aria-label="Remove ${escapeHtml(name)}">×</button></span>`).join("")}</div>
          <input id="required-skill-input" type="text" maxlength="120" placeholder="Type a required skill and press Enter">
        </div>
        <div class="field skill-tag-field">
          <span>Preferred skills</span>
          <div class="skill-tags" id="preferred-skills">${preferredSkills.map((name) => `<span class="skill-chip preferred-skill-chip" data-skill-name="${escapeHtml(name)}"><span>${escapeHtml(name)}</span><button type="button" data-action="remove-preferred-skill" aria-label="Remove ${escapeHtml(name)}">×</button></span>`).join("")}</div>
          <input id="preferred-skill-input" type="text" maxlength="120" placeholder="Type a preferred skill and press Enter">
        </div>
      </div>
    </fieldset>
    <fieldset class="posting-section">
      <legend>Matching weight</legend>
      <label class="field"><span>Weight</span><input name="weight" type="number" min="0.01" step="0.01" required data-original-weight="${escapeHtml(job.weight ?? 1.0)}" value="${escapeHtml(job.weight ?? 1.0)}"></label>
      <p class="field-hint">Used separately from the requirement details; defaults to 1.0.</p>
    </fieldset>
    <div class="form-actions field-span">
      <button type="button" class="button button-secondary" data-action="close-modal">Cancel</button>
      <button type="submit" class="button button-primary">${jobId ? "Save changes" : "Create draft"}</button>
    </div>
  </form>`;
}

export function buildPostingPayload(form, isUpdate = false) {
  const payload = {
    job_title_id: Number(fieldValue(form, "job_title_id")),
    title: fieldValue(form, "title").trim(),
    description: fieldValue(form, "description").trim(),
    location: fieldValue(form, "location").trim() || null,
    employment_type: fieldValue(form, "employment_type"),
    experience_level: fieldValue(form, "experience_level") || null,
  };
  payload.weight = Number(fieldValue(form, "weight"));
  const responsibilities = fieldValue(form, "responsibilities");
  const requirements = fieldValue(form, "requirements");
  const education = collectEducation(form);
  const skills = collectSkills(form);
  payload.schema_definition = {
    responsibilities: responsibilities.trim(),
    requirements: requirements.trim(),
    location_required: fieldValue(form, "location_priority") === "true",
    experience_level_required: fieldValue(form, "experience_priority") === "true",
    education,
    skills,
  };

  return payload;
}

export function handlePostingEditorClick(button) {
  const action = button.dataset.action;
  const educationList = document.querySelector("#education-list");
  const form = button.closest("form");

  if (action === "add-education" && educationList) {
    educationList.insertAdjacentHTML("beforeend", renderEducationEntry());
    document.querySelector("#education-empty").hidden = true;
    return true;
  }
  if (action === "remove-education") {
    button.closest("[data-education-entry]")?.remove();
    if (educationList && !educationList.children.length) {
      document.querySelector("#education-empty").hidden = false;
    }
    return true;
  }
  if (action === "add-field-study") {
    const list = button.closest("[data-education-entry]")?.querySelector("[data-field-study-list]");
    if (list) {
      list.insertAdjacentHTML("beforeend", `<div class="repeat-input-row" data-field-study>
        <input type="text" data-field-study-value required maxlength="120" placeholder="e.g. Computer Science">
        <button type="button" class="button button-quiet button-icon" data-action="remove-field-study" aria-label="Remove field of study">×</button>
      </div>`);
    }
    return true;
  }
  if (action === "remove-field-study") {
    const row = button.closest("[data-field-study]");
    const list = row?.parentElement;
    if (row && list?.children.length > 1) row.remove();
    else if (row) row.querySelector("[data-field-study-value]").value = "";
    return true;
  }
  if (action === "remove-required-skill") {
    button.closest("[data-skill-name]")?.remove();
    return true;
  }
  if (action === "remove-preferred-skill") {
    button.closest("[data-skill-name]")?.remove();
    return true;
  }
  if (button.dataset.action === "noop") {
    return true;
  }
  return false;
}
