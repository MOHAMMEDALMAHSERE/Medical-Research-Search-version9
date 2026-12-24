// Keep the speaker visible as the presenter navigates within the demo tab.
const key = "medical-research.presenter";
document.querySelectorAll("[data-presenter]").forEach(item => {
    item.addEventListener("click", () => {
        sessionStorage.setItem(key, item.dataset.presenter);
    });
});
function refreshSpeaker() {
    const name = sessionStorage.getItem(key);
    const badge = document.getElementById("speaker");
    badge.hidden = !name || location.pathname === "/demo";
    badge.querySelector("span").textContent = name || "";
}
window.addEventListener("pageshow", refreshSpeaker);
