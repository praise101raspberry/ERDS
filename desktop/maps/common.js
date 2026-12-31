// Shared by the live map and the location picker

function createMap() {
    const map = L.map("map").setView([-25.7479, 28.2293], 13);

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors"
    }).addTo(map);

    L.control.scale().addTo(map);

    return map;
}
