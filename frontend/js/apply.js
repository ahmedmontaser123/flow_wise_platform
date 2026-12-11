import { api } from "./api.js";
import { EXPERIENCE_LEVELS } from "./posting-form.js";
import { initSkillsAutocomplete } from "./skills-autocomplete.js";

const jobCard = document.querySelector("#job-card");
const pageError = document.querySelector("#page-error");
const fileInput = document.querySelector("#cv-file");
const fileName = document.querySelector("#file-name");
const uploadState = document.querySelector("#upload-state");
const applicationSection = document.querySelector("#application-section");
const applicationForm = document.querySelector("#application-form");
const applicationStatus = document.querySelector("#application-status");
const successCard = document.querySelector("#success-card");

const LANGUAGE_PROFICIENCIES = [
  { value: "beginner", label: "Beginner" },
  { value: "intermediate", label: "Intermediate" },
  { value: "fluent", label: "Fluent" },
  { value: "nateive", label: "Native" },
  { value: "mother toungue", label: "Mother tongue" },
];

const jobId = new URLSearchParams(window.location.search).get("job_id");
const state = {
  busy: false,
  submitted: false,
  uploading: false,
  fileId: null,
  selectionId: 0,
  removedParsedSkills: new Set(),
  formReady: false,
  parsedData: null,
};

uploadState.textContent = "Select a PDF CV to upload and parse it automatically.";

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function formatLabel(value) {
  return String(value ?? "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function showNotice(message, kind = "error") {
  applicationStatus.textContent = message;
  applicationStatus.className = `notice notice-${kind}`;
  applicationStatus.hidden = false;
}

function hideNotice() {
  applicationStatus.hidden = true;
  applicationStatus.textContent = "";
}

function renderJob(job) {
  const metadata = [
    job.company_name,
    job.location,
    formatLabel(job.employment_type),
    job.experience_level,
  ].filter(Boolean);

  jobCard.innerHTML = `
    <p class="eyebrow">OPEN POSITION</p>
    <h2 id="job-title">${escapeHtml(job.title)}</h2>
    <div class="job-meta">${metadata.map((item) => `<span>${escapeHtml(item)}</span>`).join("")}</div>
    <p class="job-description">${escapeHtml(job.description)}</p>
    ${job.responsibilities ? `<section class="job-extra"><h3>Responsibilities</h3><p>${escapeHtml(job.responsibilities)}</p></section>` : ""}
    ${job.requirements ? `<section class="job-extra"><h3>Requirements</h3><p>${escapeHtml(job.requirements)}</p></section>` : ""}
  `;
}

function educationEntry(values = {}, parsed = false) {
  return `<div class="entry-card education-entry" ${parsed ? 'data-cv-parsed="true"' : ""}>
    <div class="entry-field"><label>Degree</label><input name="degree" type="text" required value="${escapeHtml(values.degree)}"></div>
    <div class="entry-field"><label>University</label><input name="University" type="text" required value="${escapeHtml(values.University)}"></div>
    <div class="entry-field"><label>Field of study</label><input name="field_of_study" type="text" required value="${escapeHtml(values.field_of_study)}"></div>
    <div class="entry-field"><label>Graduation year</label><input name="graduation_year" type="text" required value="${escapeHtml(values.graduation_year)}"></div>
    <button class="icon-button" type="button" data-entry-action="remove" aria-label="Remove education entry">×</button>
  </div>`;
}

function languageEntry() {
  const proficiencyOptions = LANGUAGE_PROFICIENCIES.map(({ value, label }) =>
    `<option value="${escapeHtml(value)}">${escapeHtml(label)}</option>`
  ).join("");
  return `<div class="entry-card language-entry">
    <div class="entry-field"><label>Language</label><input name="language" type="text" required></div>
    <div class="entry-field"><label>Proficiency</label><select name="proficiency" required>
      <option value="" selected disabled>Select proficiency</option>${proficiencyOptions}
    </select></div>
    <button class="icon-button" type="button" data-entry-action="remove" aria-label="Remove language entry">×</button>
  </div>`;
}

function experienceLevelOptions() {
  return [
    `<option value="">Select experience level</option>`,
    ...EXPERIENCE_LEVELS.map((value) =>
      `<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`
    ),
  ].join("");
}

function renderApplicationForm() {
  applicationForm.innerHTML = `
    <section class="form-section">
      <h3>Personal information</h3>
      <div class="field-grid">
        <div class="field">
          <label for="full-name">Full name <span aria-hidden="true">*</span></label>
          <input id="full-name" name="full_name" type="text" required maxlength="150" autocomplete="name">
        </div>
        <div class="field">
          <label for="email">Email <span aria-hidden="true">*</span></label>
          <input id="email" name="email" type="email" required maxlength="255" autocomplete="email">
        </div>
        <div class="field">
          <label for="phone">Phone</label>
          <input id="phone" name="phone" type="tel" maxlength="20" autocomplete="tel">
        </div>
        <div class="field">
          <label for="location">Location</label>
          <input id="location" name="location" type="text" autocomplete="address-level2">
        </div>
        <div class="field field-wide">
          <label for="summary">Professional summary</label>
          <textarea id="summary" name="summary"></textarea>
        </div>
        <div class="field">
          <label for="experience-level">Experience level</label>
          <select id="experience-level" name="experience_level">
            ${experienceLevelOptions()}
          </select>
        </div>
        <div class="field">
          <label for="experience-years">Years of experience</label>
          <input id="experience-years" name="experience_years" type="number" min="0" step="1">
        </div>
        <div class="field">
          <label for="github-link">GitHub link (optional)</label>
          <input id="github-link" name="github_link" type="text" autocomplete="url">
        </div>
        <div class="field">
          <label for="linkedin-link">LinkedIn link (optional)</label>
          <input id="linkedin-link" name="linkedin_link" type="text" autocomplete="url">
        </div>
      </div>
    </section>
    <section class="form-section">
      <h3>Education</h3>
      <div id="education-list" class="repeat-list"></div>
      <button class="button button-secondary" type="button" data-entry-action="add-education">Add education</button>
    </section>
    <section class="form-section">
      <h3>Skills</h3>
      <div id="skills-tags" class="skill-tags" role="list" aria-label="Added skills"></div>
      <div class="skill-input-row">
        <input id="skill-input" type="text" maxlength="120" aria-label="Add a skill" placeholder="Type a skill and press Enter">
        <button class="button button-secondary" type="button" data-entry-action="add-skill">Add skill</button>
      </div>
    </section>
    <section class="form-section">
      <h3>Languages</h3>
      <div id="languages-list" class="repeat-list"></div>
      <button class="button button-secondary" type="button" data-entry-action="add-language">Add language</button>
    </section>
    <div class="form-actions">
      <button id="submit-button" class="button button-primary" type="submit">Submit application</button>
    </div>
  `;
  applicationSection.hidden = false;
  initSkillsAutocomplete(applicationForm.querySelector("#skill-input"), {
    onAdd: addSkillTag,
  });
  state.formReady = true;
  if (state.parsedData) {
    populateApplicationForm(state.parsedData);
    state.parsedData = null;
  }
  updateSubmitButton();
}

function candidateDataFromForm() {
  const optionalText = (name) => {
    const value = applicationForm.elements[name].value;
    return value === "" ? null : value;
  };
  const yearsValue = applicationForm.elements.experience_years.value;
  const portfolio = [
    applicationForm.elements.github_link.value,
    applicationForm.elements.linkedin_link.value,
  ].filter((value) => value !== "");

  return {
    full_name: applicationForm.elements.full_name.value,
    email: applicationForm.elements.email.value,
    phone: optionalText("phone"),
    location: optionalText("location"),
    summary: optionalText("summary"),
    education: Array.from(applicationForm.querySelectorAll(".education-entry")).map((entry) => ({
      degree: entry.querySelector('[name="degree"]').value,
      University: entry.querySelector('[name="University"]').value,
      field_of_study: entry.querySelector('[name="field_of_study"]').value,
      graduation_year: entry.querySelector('[name="graduation_year"]').value,
    })),
    experience_level: optionalText("experience_level"),
    experience_years: yearsValue === "" ? null : Number(yearsValue),
    skills: Array.from(applicationForm.querySelectorAll(".skill-chip"))
      .map((chip) => chip.dataset.skillName),
    languages: Array.from(applicationForm.querySelectorAll(".language-entry")).map((entry) => ({
      language: entry.querySelector('[name="language"]').value,
      proficiency: entry.querySelector('[name="proficiency"]').value,
    })),
    portfolio,
  };
}

function addSkillTag(value = applicationForm.querySelector("#skill-input").value, { parsed = false } = {}) {
  const input = applicationForm.querySelector("#skill-input");
  const skill = String(value ?? "").trim();
  if (!skill) {
    if (!parsed) {
      input.value = "";
      input.focus();
    }
    return false;
  }

  const normalizedSkill = skill.toLocaleLowerCase();
  const alreadyAdded = Array.from(applicationForm.querySelectorAll(".skill-chip"))
    .some((chip) => (chip.dataset.skillName || "").trim().toLocaleLowerCase() === normalizedSkill);
  if (alreadyAdded) {
    if (!parsed) {
      input.value = "";
      input.focus();
    }
    return false;
  }

  const tag = document.createElement("span");
  tag.className = "skill-chip";
  tag.dataset.skillName = skill;
  if (parsed) tag.dataset.cvParsed = "true";
  tag.setAttribute("role", "listitem");

  const label = document.createElement("span");
  label.textContent = skill;

  const removeButton = document.createElement("button");
  removeButton.type = "button";
  removeButton.dataset.entryAction = "remove-skill";
  removeButton.setAttribute("aria-label", `Remove ${skill}`);
  removeButton.textContent = "×";

  tag.append(label, removeButton);
  applicationForm.querySelector("#skills-tags").append(tag);
  if (!parsed) {
    input.value = "";
    input.focus();
  }
  return true;
}

function updateSubmitButton() {
  const submitButton = applicationForm.querySelector("#submit-button");
  if (submitButton) {
    submitButton.disabled = state.busy || state.uploading || state.submitted;
  }
}

function validateCvFile(file) {
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    return "Choose a file with a .pdf extension.";
  }
  if (file.size > 10485760) {
    return "The CV exceeds the 10 MB upload limit.";
  }
  return null;
}

function markApplicationFieldEdited(event) {
  const field = event.target;
  if (field.matches('[name="full_name"], [name="email"], [name="phone"]')) {
    field.dataset.cvUserEdited = "true";
  }

  const education = field.closest(".education-entry");
  if (education?.dataset.cvParsed === "true") {
    education.dataset.cvUserEdited = "true";
  }
}

function populateApplicationForm(data) {
  const parsedFields = {
    full_name: data.name,
    email: data.email,
    phone: data.phone,
  };

  for (const [name, value] of Object.entries(parsedFields)) {
    const field = applicationForm.elements.namedItem(name);
    if (!field || field.dataset.cvUserEdited === "true") continue;

    const parsedValue = typeof value === "string" ? value.trim() : "";
    if (parsedValue) {
      field.value = parsedValue;
      field.dataset.cvAutofilled = "true";
    } else if (field.dataset.cvAutofilled === "true") {
      field.value = "";
      delete field.dataset.cvAutofilled;
    }
  }

  applicationForm.querySelectorAll(".education-entry[data-cv-parsed]").forEach((entry) => {
    if (entry.dataset.cvUserEdited !== "true") entry.remove();
  });
  if (Array.isArray(data.education)) {
    for (const item of data.education) {
      const education = {
        degree: item?.degree ?? "",
        University: item?.institution ?? "",
        field_of_study: "",
        graduation_year: item?.year ?? "",
      };
      if (Object.values(education).some((value) => String(value).trim())) {
        applicationForm.querySelector("#education-list").insertAdjacentHTML(
          "beforeend",
          educationEntry(education, true),
        );
      }
    }
  }

  applicationForm.querySelectorAll(".skill-chip[data-cv-parsed]").forEach((tag) => tag.remove());
  if (Array.isArray(data.skills)) {
    for (const skill of data.skills) {
      const value = typeof skill === "string" ? skill.trim() : "";
      if (value && !state.removedParsedSkills.has(value.toLocaleLowerCase())) {
        addSkillTag(value, { parsed: true });
      }
    }
  }
}

async function uploadAndParseCv(file, selectionId) {
  state.uploading = true;
  updateSubmitButton();
  uploadState.textContent = "Uploading your CV…";

  const cvForm = new FormData();
  cvForm.append("file", file);

  try {
    const upload = await api.post(
      `/api/v1/cv/upload/${encodeURIComponent(jobId)}`,
      null,
      { form: cvForm, auth: false },
    );
    if (selectionId !== state.selectionId || state.submitted) return;
    if (typeof upload?.file_id !== "string" || !upload.file_id) {
      throw new Error("The CV upload response did not include a file reference.");
    }

    state.fileId = upload.file_id;
    state.uploading = false;
    updateSubmitButton();
    uploadState.textContent = "CV uploaded. Parsing your information…";

    const parsed = await api.post(
      `/api/v1/cv/process/${encodeURIComponent(jobId)}?file_id=${encodeURIComponent(upload.file_id)}`,
      null,
      { auth: false },
    );
    if (selectionId !== state.selectionId || state.busy || state.submitted) return;
    if (!parsed?.data || typeof parsed.data !== "object" || Array.isArray(parsed.data)) {
      throw new Error("The CV parser returned an invalid response.");
    }

    state.parsedData = parsed.data;
    if (state.formReady) {
      populateApplicationForm(state.parsedData);
      state.parsedData = null;
    }
    hideNotice();
    uploadState.textContent = "CV parsed. Review and edit your application before submitting.";
  } catch (error) {
    if (selectionId !== state.selectionId || state.busy || state.submitted) return;

    if (!state.fileId) {
      uploadState.textContent = "CV upload failed. Select the file again to retry.";
      showNotice(error instanceof Error ? error.message : "CV upload failed.");
    } else {
      uploadState.textContent = "CV uploaded, but parsing failed. You can complete the form manually.";
      showNotice(
        error instanceof Error
          ? `CV parsing failed: ${error.message} You can complete the form manually.`
          : "CV parsing failed. You can complete the form manually.",
      );
    }
  } finally {
    if (selectionId === state.selectionId && state.uploading) {
      state.uploading = false;
      updateSubmitButton();
    }
  }
}

async function loadJob() {
  if (!jobId) {
    pageError.textContent = "The application link is invalid.";
    pageError.hidden = false;
    jobCard.hidden = true;
    return;
  }

  try {
    const job = await api.get(`/api/v1/jobs/${encodeURIComponent(jobId)}`, { auth: false });
    renderJob(job);
    renderApplicationForm();
  } catch (error) {
    jobCard.hidden = true;
    pageError.textContent = error instanceof Error ? error.message : "Could not load this job.";
    pageError.hidden = false;
  }
}

applicationForm.addEventListener("click", (event) => {
  const button = event.target.closest("[data-entry-action]");
  if (!button) return;

  switch (button.dataset.entryAction) {
    case "add-education":
      applicationForm.querySelector("#education-list").insertAdjacentHTML("beforeend", educationEntry());
      break;
    case "add-skill":
      addSkillTag();
      break;
    case "remove-skill":
      {
        const tag = button.closest(".skill-chip");
        if (tag?.dataset.cvParsed === "true") {
          state.removedParsedSkills.add((tag.dataset.skillName || "").toLocaleLowerCase());
        }
        tag?.remove();
      }
      break;
    case "add-language":
      applicationForm.querySelector("#languages-list").insertAdjacentHTML("beforeend", languageEntry());
      break;
    case "remove":
      button.closest(".entry-card").remove();
      break;
    default:
      break;
  }
});

applicationForm.addEventListener("input", markApplicationFieldEdited);
applicationForm.addEventListener("change", markApplicationFieldEdited);

fileInput.addEventListener("change", async () => {
  const selectionId = ++state.selectionId;
  const file = fileInput.files?.[0];
  state.fileId = null;
  state.uploading = false;
  state.parsedData = null;
  fileName.textContent = file ? file.name : "PDF only";
  hideNotice();

  if (!file) {
    uploadState.textContent = "Select a PDF CV to upload and parse it automatically.";
    updateSubmitButton();
    return;
  }

  const validationError = validateCvFile(file);
  if (validationError) {
    uploadState.textContent = validationError;
    showNotice(validationError);
    updateSubmitButton();
    return;
  }
  if (!jobId) {
    const message = "The application link is invalid.";
    uploadState.textContent = message;
    showNotice(message);
    updateSubmitButton();
    return;
  }

  uploadAndParseCv(file, selectionId);
});

applicationForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (state.busy || state.submitted) return;
  if (state.uploading) {
    showNotice("Wait for the CV upload to finish before submitting.");
    return;
  }
  if (!applicationForm.reportValidity()) return;

  const file = fileInput.files?.[0];
  if (!file) {
    fileInput.reportValidity();
    showNotice("Choose a PDF CV to continue.");
    return;
  }
  const validationError = validateCvFile(file);
  if (validationError) {
    showNotice(validationError);
    return;
  }
  if (!state.fileId) {
    showNotice("Wait for the selected CV to upload successfully before submitting.");
    return;
  }

  hideNotice();
  state.busy = true;
  const fileId = state.fileId;
  fileInput.disabled = true;
  updateSubmitButton();

  try {
    uploadState.textContent = "Submitting your application…";
    const form = new FormData();
    form.append("candidate_data", JSON.stringify(candidateDataFromForm()));
    form.append("file_id", fileId);
    await api.post(`/api/v1/jobs/${encodeURIComponent(jobId)}/applications`, null, { form, auth: false });

    uploadState.textContent = "Your CV and application were submitted successfully.";
    state.submitted = true;
    applicationForm.querySelectorAll("input, button, textarea, select").forEach((item) => {
      item.disabled = true;
    });
    fileInput.disabled = true;
    showNotice("Your application was submitted successfully.", "success");
    successCard.hidden = false;
    successCard.scrollIntoView({ behavior: "smooth", block: "center" });
  } catch (error) {
    fileInput.disabled = false;
    uploadState.textContent = "Your CV is uploaded. You can try submitting your application again.";
    showNotice(error instanceof Error ? error.message : "Application submission failed.");
  } finally {
    state.busy = false;
    updateSubmitButton();
  }
});

loadJob();
