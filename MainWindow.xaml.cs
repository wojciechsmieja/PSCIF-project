using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.IO.Ports;
using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Windows;
using System.Windows.Input;

namespace StreamDeckConfigurator
{
    public partial class MainWindow : Window, INotifyPropertyChanged
    {
        private Pad _selectedPad;
        private string _devicePort;

        private readonly Dictionary<string, string> _actionMappings = new Dictionary<string, string>
        {
            { "Otwórz aplikację", "open_app" },
            { "Start / Stop muzyka", "toggle_music" },
            { "Screenshot", "take_screenshot" },
            { "Nagrywanie", "toggle_recording" },
            { "Wycziszenie mikrofonu", "mute_mic" },
            { "Otwórz przeglądarkę", "open_browser" },
            { "Otwórz Discord", "open_discord" },
            { "Otwórz Spotify", "open_spotify" },
            { "Otwórz Ustawienia Windows", "open_settings" }
        };

        public ObservableCollection<Pad> Pads { get; set; }
        public ObservableCollection<ColorInfo> Colors { get; } = new ObservableCollection<ColorInfo>
        {
            new ColorInfo { Name = "Czerwony", HexValue = "#FF0000" },
            new ColorInfo { Name = "Zielony", HexValue = "#00FF00" },
            new ColorInfo { Name = "Niebieski", HexValue = "#009dff" },
            new ColorInfo { Name = "Żółty", HexValue = "#FFFF00" },
            new ColorInfo { Name = "Fioletowy", HexValue = "#800080" },
            new ColorInfo { Name = "Cyjan", HexValue = "#00FFFF" },
            new ColorInfo { Name = "Pomarańczowy", HexValue = "#FFA500" },
            new ColorInfo { Name = "Biały", HexValue = "#FFFFFF" },
            new ColorInfo { Name = "Różowy", HexValue = "#FFC0CB" }
        };
        public ObservableCollection<string> Actions { get; } = new ObservableCollection<string> { "Otwórz aplikację", "Start / Stop muzyka", "Screenshot", "Nagrywanie", "Wycziszenie mikrofonu", "Otwórz przeglądarkę", "Otwórz Discord", "Otwórz Spotify", "Otwórz Ustawienia Windows" };
        public ObservableCollection<string> Icons { get; } = new ObservableCollection<string> { "🚀", "🎵", "🌐", "🔇", "📸", "🔴", "💬", "🎧", "⚙️" };
        
        private string _connectionStatus = "Odłączono";
        public string ConnectionStatus
        {
            get => _connectionStatus;
            set { _connectionStatus = value; OnPropertyChanged(); }
        }

        public Pad SelectedPad
        {
            get => _selectedPad;
            set { _selectedPad = value; OnPropertyChanged(); }
        }

        public ICommand SelectPadCommand { get; }
        public ICommand SendToDeckCommand { get; }
        public ICommand FindDeviceCommand { get; }

        public MainWindow()
        {
            InitializeComponent();
            DataContext = this;

            string configFile = "streamdeck_config.json";

            if (File.Exists(configFile))
            {
                string jsonString = File.ReadAllText(configFile);
                Pads = JsonSerializer.Deserialize<ObservableCollection<Pad>>(jsonString);
            }
            else
            {
                Pads = new ObservableCollection<Pad>
                {
                    new Pad { Name = "Aplikacja", Action = "Otwórz aplikację", Color = "#FF0000", Icon = "🚀" },
                    new Pad { Name = "Muzyka", Action = "Start / Stop muzyka", Color = "#00FF00", Icon = "🎵" },
                    new Pad { Name = "Przeglądarka", Action = "Otwórz przeglądarkę", Color = "#0000FF", Icon = "🌐" },
                    new Pad { Name = "Wycisz", Action = "Wycziszenie mikrofonu", Color = "#FFFF00", Icon = "🔇" },
                    new Pad { Name = "Screenshot", Action = "Screenshot", Color = "#800080", Icon = "📸" },
                    new Pad { Name = "Nagraj", Action = "Nagrywanie", Color = "#00FFFF", Icon = "🔴" },
                    new Pad { Name = "Discord", Action = "Otwórz Discord", Color = "#FFA500", Icon = "💬" },
                    new Pad { Name = "Spotify", Action = "Otwórz Spotify", Color = "#FFFFFF", Icon = "🎧" },
                    new Pad { Name = "Ustawienia", Action = "Otwórz Ustawienia Windows", Color = "#FFC0CB", Icon = "⚙️" }
                };
            }

            SelectPadCommand = new RelayCommand(SelectPad, CanSelectPad);
            SendToDeckCommand = new RelayCommand(SendAllConfigurationsToDeck, CanSendConfiguration);
            FindDeviceCommand = new RelayCommand(FindDevice, null);

            Loaded += (s, e) => FindDevice(null);

            if (Pads.Count > 0)
            {
                SelectPad(Pads[0]);
            }
        }

        private void FindDevice(object parameter)
        {
            _devicePort = FindStreamDeckPort();
            if (!string.IsNullOrEmpty(_devicePort))
            {
                ConnectionStatus = $"Połączono ({_devicePort})";
                MessageBox.Show($"Znaleziono Stream Deck na porcie {_devicePort}!", "Urządzenie znalezione", MessageBoxButton.OK, MessageBoxImage.Information);
            }
            else
            {
                ConnectionStatus = "Odłączono";
                MessageBox.Show("Nie można znaleźć urządzenia Stream Deck. Upewnij się, że jest podłączone i spróbuj ponownie.", "Błąd", MessageBoxButton.OK, MessageBoxImage.Warning);
            }
        }

        private string FindStreamDeckPort()
        {
            string[] portNames = SerialPort.GetPortNames();
            foreach (string portName in portNames)
            {
                using (var port = new SerialPort(portName, 9600))
                {
                    try
                    {
                        port.ReadTimeout = 500;
                        port.Open();
                        port.WriteLine("IDENTIFY_STREAMDECK");
                        string response = port.ReadLine();
                        if (response.Trim() == "STREAMDECK_PICO_W_OK")
                        {
                            return portName;
                        }
                    }
                    catch (System.Exception ex)
                    {
                        Debug.WriteLine($"Failed to check port {portName}: {ex.Message}");
                    }
                }
            }
            return null;
        }

        private void SelectPad(object pad)
        {
            if (pad is Pad p)
                SelectedPad = p;
        }

        private bool CanSelectPad(object parameter)
        {
            return true;
        }

        private void SendAllConfigurationsToDeck(object parameter)
        {
            var keyConfigurations = new List<object>();
            int keyIndex = 0;

            foreach (var pad in Pads)
            {
                if (_actionMappings.TryGetValue(pad.Action, out string actionId))
                {
                    keyConfigurations.Add(new
                    {
                        key = keyIndex,
                        action = actionId,
                        color = pad.Color
                    });
                }
                keyIndex++;
            }

            var finalPayload = new
            {
                type = "full_config",
                payload = keyConfigurations
            };

            string jsonStringForDeck = JsonSerializer.Serialize(finalPayload, new JsonSerializerOptions { WriteIndented = true });
            
            // TODO: Send jsonStringForDeck to the _devicePort
            Debug.WriteLine($"Would send to {_devicePort}:");
            Debug.WriteLine(jsonStringForDeck);

            string appStateJson = JsonSerializer.Serialize(Pads, new JsonSerializerOptions { WriteIndented = true });
            File.WriteAllText("streamdeck_config.json", appStateJson);

            MessageBox.Show("Konfiguracja została pomyślnie zapisana (ale nie wysłana).", "Zapisano");
        }

        private bool CanSendConfiguration(object parameter)
        {
            return true;
        }

        public event PropertyChangedEventHandler PropertyChanged;
        protected void OnPropertyChanged([CallerMemberName] string name = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
        }
    }
}
