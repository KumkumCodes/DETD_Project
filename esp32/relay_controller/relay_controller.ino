#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>


// ================= CONFIG =================
#define RELAY_PIN 23 // GPIO26
#define POLL_INTERVAL 3000  // ms



const char* WIFI_SSID = "Wolfie";
const char* WIFI_PASSWORD = "spooky123#@";
const char* SERVER_URL = "http://192.168.0.235:5000/api/esp/dashboard";

// ================= STATE ==================
unsigned long lastPoll = 0;

// ================= SETUP ==================
void setup() {
  Serial.begin(115200);

  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, HIGH);  // SAFE: relay OFF

  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to WiFi");

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println("\nWiFi connected");
  Serial.println(WiFi.localIP());
}

// ================= LOOP ===================
void loop() {
  if (millis() - lastPoll >= POLL_INTERVAL) {
    lastPoll = millis();
    pollServer();
  }
}

// ================= FUNCTIONS ==============
void pollServer() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi disconnected");
    return;
  }

  HTTPClient http;
  http.begin(SERVER_URL);

  // Send API key (make sure server checks this on /api/esp/dashboard or /api/dashboard
  http.addHeader("X-ESP-KEY", "mysecret123");

  int code = http.GET();
  String body = http.getString();
  Serial.println(code);
  Serial.println("Response:");
  Serial.println(body);
  
  http.end();



  if (code != 200) {
    Serial.print("HTTP error: ");
    Serial.println(code);
    return;
  }

  StaticJsonDocument<1024> doc;
  if (deserializeJson(doc, body)) {
    Serial.println("JSON parse error");
    return;
  }
// If your server sends relayStatus as number (0/1), handle that too
  // Preferred: server returns relayStatus as 0 or 1 (int)
  // Example: {"relayStatus":1, "operatingMode":"AUTO"}


  const char* mode = doc["operatingMode"];
  int relayVal = -1;

  // Handle relayStatus as string ("ON"/"OFF") or int (1/0)
  if (doc["relayStatus"].is<const char*>()) {
    const char* relayStr = doc["relayStatus"];
    relayVal = (relayStr && strcmp(relayStr, "ON") == 0) ? 1 : 0;
  } else if (doc["relayStatus"].is<int>()) {
    relayVal = doc["relayStatus"].as<int>();
  }

  if (relayVal == 1) {
    digitalWrite(RELAY_PIN, LOW);   // Active-LOW relay
  } else if (relayVal == 0) {
    digitalWrite(RELAY_PIN, HIGH);
  } else {
    Serial.println("relayStatus missing or invalid format");
    return;
  }

  // Small delay to let relay settle
  delay(50);

  Serial.print("Mode=");
  Serial.print(mode ? mode : "?");
  Serial.print(" Relay=");
  Serial.println(relayVal ? "ON" : "OFF");
}

