import csv
from netmiko import ConnectHandler
import sys

# Ensure the script prints in UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

# Function to read CSV and return data
def read_csv(file_path):
    with open(file_path, mode='r') as file:
        reader = csv.DictReader(file)
        return [row for row in reader]

# Read devices and commands from CSV files
devices = read_csv('C:\\BulkSSH\\devices.csv')
commands = read_csv('C:\\BulkSSH\\poly_migrationcommands.csv')



# Iterate through devices and execute commands
for device in devices:
    try:
        # Define device parameters
        connection_params = {
            'device_type': 'generic_termserver',  # Adjust as needed
            'host': device['host'],
            'username': device['username'],
            'password': device['password'],
            'port': int(device['port']),
            'fast_cli': False,  # Avoid command buffer issues
        }

        # Establish connection
        connection = ConnectHandler(**connection_params)
        connection.expect_string = r'^\s*$'  # Handle blank/whitespace prompts

        print(f"Connected to {device['host']}")

        # Execute commands
        for cmd in commands:
            output = connection.send_command_timing(cmd['command'])
            print(f"Executed on {device['host']}: {cmd['command']}")
            print(f"Output:\n{output}")

        # Disconnect
        connection.disconnect()
        print(f"Disconnected from {device['host']}")

    except Exception as e:
        print(f"Failed to process {device['host']}: {e}")
