cat << 'EOF' > ~/ros2-autoware-carla-turn-signals/README.md
# Integracja ROS 2 + Autoware + CARLA: Węzeł `CarlaTurnSignalBridge` oraz konfiguracja sensorów

**Przedmiot:** Projektowanie systemów autonomicznych  
**Uczelnia:** Politechnika Opolska, Wydział Informatyki (Rok akademicki 2026/2027)  
**Prowadzący:** dr inż. Paweł Michalski  
**Autorzy:** Patryk Moś, Szymon Nabrzuchowski, Jakub Neugebauer  

---

## Opis projektu

Repozytorium zawiera kompletne środowisko uruchomieniowe **ROS 2 Jazzy + Autoware Universe + CARLA 0.9.16** (oparte na `PanHassan/Carla-Autoware-Bridge`, gałąź `autoware-1.9-carla-0.9.16`) wraz z autorskimi rozszerzeniami, plikami konfiguracyjnymi oraz zarejestrowanymi danymi telemetrycznymi.

Zakres zrealizowanych prac:
1. **Węzeł `CarlaTurnSignalBridge` (`src/carla_turn_signal_bridge.py`):** Węzeł ROS 2 (20 Hz) realizujący predykcyjną detekcję manewrów skrętu na podstawie planowanej trajektorii (`/planning/scenario_planning/trajectory`), komend sterujących (`/control/command/control_cmd`) oraz topologii mapy OpenDRIVE (`is_junction`). Synchronizuje miganie świateł pojazdu w CARLA (`LeftBlinker` / `RightBlinker`) z wizualizacją w RViz2 (`/rviz/turn_indicators_status`).
2. **Modyfikacja parametrów sensora (`config/sensor_mapping_light_weight.yaml`):** Zmiana poziomego kąta widzenia przedniej kamery RGB (`CAM_FRONT`) z domyślnych `120.0°` na `50.0°`.
3. **Konfiguracja RViz2 (`config/autoware.rviz`):** Przekierowanie tematów kierunkowskazów i świateł awaryjnych na tematy publikowane przez autorski węzeł.
4. **Rejestracja i analiza przejazdu (`recordings/`):** Zapis telemetrii z autonomicznego przejazdu na mapie `Town01` w formacie `.mcap` (`ros2 bag`) oraz wyeksportowany log tekstowy.

---

## Struktura repozytorium

```text
├── autoware/                              # Pliki konfiguracyjne stosu Autoware
├── docker/                                # Definicje obrazów Docker (Autoware + CARLA)
├── compose.yaml                           # Konfiguracja Docker Compose
├── ws/                                    # Katalog współdzielony montowany w kontenerze
├── src/
│   └── carla_turn_signal_bridge.py        # Implementacja węzła ROS 2 CarlaTurnSignalBridge
├── config/
│   ├── sensor_mapping_light_weight.yaml   # Zmodyfikowany plik z FOV = 50.0 dla CAM_FRONT
│   └── autoware.rviz                      # Konfiguracja RViz2 z przekierowanymi tematami
├── scripts/
│   ├── apply_custom_configs.sh            # Skrypt aplikujący zmiany w kontenerze Autoware
│   └── ...                                # Skrypty uruchamiające kontenery i mapy
├── recordings/
│   ├── przejazd_kierunkowskazy/           # Nagranie ros2 bag (metadata.yaml + .mcap)
│   └── dane_kierunkowskazy.txt            # Wyeksportowane komunikaty /rviz/turn_indicators_status
└── docs/
    └── Projektowanie_systemow_autonomicznych_Sprawozdanie.pdf
```

## Instrukcja uruchomienia (Quick Start)
### 1. Pobranie repozytorium i uruchomienie kontenerów
```Bash
git clone https://github.com/M0SIEK/ros2-autoware-carla-turn-signals.git
cd ros2-autoware-carla-turn-signals
docker compose up -d
```

### 2. Aplikacja własnych plików konfiguracyjnych i uruchomienie symulacji

Wejdź do kontenera Autoware (pliki carla_turn_signal_bridge.py oraz apply_custom_configs.sh są już przygotowane w katalogu współdzielonym ws/):
```Bash
./scripts/aw_shell.sh
```

Wewnątrz kontenera wykonaj:
```Bash
./apply_custom_configs.sh
carla-aw
```

### 3. Uruchomienie mostu kierunkowskazów

W drugim terminalu wejdź do kontenera (./scripts/aw_shell.sh) i uruchom węzeł:
```Bash
python3 carla_turn_signal_bridge.py
```

## Odtworzenie nagrania telemetrycznego (bez uruchamiania CARLA)

W celu weryfikacji zarejestrowanych sygnałów kierunkowskazów w środowisku ROS 2:
```Bash
# Terminal 1 – odtworzenie nagrania
ros2 bag play recordings/przejazd_kierunkowskazy

# Terminal 2 – podgląd stanu kierunkowskazów w czasie rzeczywistym
ros2 topic echo /rviz/turn_indicators_status
```

