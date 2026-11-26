document.addEventListener("DOMContentLoaded", () => {
  // Mobile sidebar drawer toggle
  const sidebar = document.getElementById("sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  const toggleBtn = document.getElementById("mobile-menu-toggle");

  function closeSidebar() {
    if (sidebar) sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("open");
  }

  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      if (backdrop) backdrop.classList.toggle("open");
    });
  }
  if (backdrop) {
    backdrop.addEventListener("click", closeSidebar);
  }

  // Format UTC ISO timestamps into the user's local browser timezone
  document.querySelectorAll("time.local-dt[data-iso]").forEach((el) => {
    const iso = el.getAttribute("data-iso");
    if (!iso) return;
    const normalized = iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`;
    const date = new Date(normalized);
    if (!Number.isNaN(date.getTime())) {
      el.textContent = date.toLocaleString(undefined, {
        year: "numeric",
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      });
      el.title = `UTC: ${iso}`;
    }
  });

  // Live image upload preview on /scan
  const fileInput = document.getElementById("kit_image");
  const previewBox = document.getElementById("image-preview-box");
  const previewImg = document.getElementById("image-preview-el");
  const fileMeta = document.getElementById("image-preview-meta");

  if (fileInput && previewBox && previewImg) {
    fileInput.addEventListener("change", () => {
      const file = fileInput.files && fileInput.files[0];
      if (!file) {
        previewBox.hidden = true;
        return;
      }
      const reader = new FileReader();
      reader.onload = (e) => {
        previewImg.src = e.target.result;
        if (fileMeta) {
          const kb = (file.size / 1024).toFixed(1);
          fileMeta.textContent = `${file.name} (${kb} KB)`;
        }
        previewBox.hidden = false;
      };
      reader.readAsDataURL(file);
    });
  }

  // Simulated Explainable AI heatmap opacity slider
  const opacitySlider = document.getElementById("overlay-opacity-slider");
  const opacityLabel = document.getElementById("overlay-opacity-value");
  const overlayLayer = document.getElementById("simulated-overlay-layer");

  if (opacitySlider && overlayLayer) {
    const syncOpacity = () => {
      const pct = Number(opacitySlider.value);
      overlayLayer.style.opacity = (pct / 100).toFixed(2);
      if (opacityLabel) opacityLabel.textContent = `${pct}%`;
    };
    opacitySlider.addEventListener("input", syncOpacity);
    syncOpacity();
  }

  // Quick fill demo login credentials on /login
  document.querySelectorAll("[data-demo-user]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const userField = document.getElementById("username");
      const passField = document.getElementById("password");
      if (userField && passField) {
        userField.value = btn.getAttribute("data-demo-user") || "";
        passField.value = btn.getAttribute("data-demo-pass") || "";
      }
    });
  });
});
