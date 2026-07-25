//////////////////////////////////////////////////////////////
// Create Map
//////////////////////////////////////////////////////////////

const map = L.map("map").setView(
    [-25.7479, 28.2293],
    13
);

//////////////////////////////////////////////////////////////
// OpenStreetMap
//////////////////////////////////////////////////////////////

L.tileLayer(
    "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap Contributors"
    }
).addTo(map);

//////////////////////////////////////////////////////////////
// Scale
//////////////////////////////////////////////////////////////

L.control.scale().addTo(map);

//////////////////////////////////////////////////////////////
// Headquarters
//////////////////////////////////////////////////////////////

L.marker([-25.7479, 28.2293])
    .addTo(map)
    .bindPopup("<b>🏢 ERDS Headquarters</b><br>Pretoria Control Centre");

//////////////////////////////////////////////////////////////
// Layer to hold incidents
//////////////////////////////////////////////////////////////

const incidentLayer = L.layerGroup();
incidentLayer.addTo(map);

//////////////////////////////////////////////////////////////
// Load incidents from FastAPI
//////////////////////////////////////////////////////////////

async function loadIncidents() {

    console.log("=================================");
    console.log("Loading incidents...");
    console.log("=================================");

    try {

        // Remove existing markers
        incidentLayer.clearLayers();

        const response = await fetch(
            "http://127.0.0.1:8000/map/incidents"
        );

        console.log("HTTP Status:", response.status);

        const incidents = await response.json();

        console.log("Incidents received:", incidents);
        console.log("Count:", incidents.length);

        incidents.forEach((incident, index) => {

            console.log("Incident:", incident);

            ////////////////////////////////////////////////////////
            // Temporary spread so markers don't overlap
            ////////////////////////////////////////////////////////

            const lat =
                incident.lat + (index * 0.002);

            const lng =
                incident.lng + (index * 0.002);

            ////////////////////////////////////////////////////////
            // Choose colour
            ////////////////////////////////////////////////////////

            let colour = "blue";

            switch (incident.priority) {

                case "Critical":
                    colour = "red";
                    break;

                case "High":
                    colour = "orange";
                    break;

                case "Medium":
                    colour = "gold";
                    break;

                case "Low":
                    colour = "green";
                    break;

            }

            ////////////////////////////////////////////////////////
            // Create marker
            ////////////////////////////////////////////////////////

            const marker = L.circleMarker(
                [lat, lng],
                {
                    radius: 10,
                    color: colour,
                    fillColor: colour,
                    fillOpacity: 0.9,
                    weight: 2
                }
            );

            ////////////////////////////////////////////////////////
            // Popup
            ////////////////////////////////////////////////////////

            marker.bindPopup(
                `
                <b>🚨 ${incident.title}</b><br><br>

                <b>ID:</b> ${incident.id}<br>

                <b>Incident:</b>
                ${incident.incident_number}<br>

                <b>Priority:</b>
                ${incident.priority}<br>

                <b>Status:</b>
                ${incident.status}
                `
            );

            ////////////////////////////////////////////////////////
            // Add marker
            ////////////////////////////////////////////////////////

            incidentLayer.addLayer(marker);

        });

        console.log("Finished drawing markers.");

    }

    catch (error) {

        console.error("FAILED TO LOAD INCIDENTS");
        console.error(error);

    }

}

//////////////////////////////////////////////////////////////
// Initial Load
//////////////////////////////////////////////////////////////

loadIncidents();

//////////////////////////////////////////////////////////////
// Refresh every 5 seconds
//////////////////////////////////////////////////////////////

setInterval(loadIncidents, 5000);