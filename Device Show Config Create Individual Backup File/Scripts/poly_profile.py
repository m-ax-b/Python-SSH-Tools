import csv
from netmiko import ConnectHandler
import sys
import datetime
import os

# Ensure the script prints in UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

# Function to read CSV and return data
def read_csv(file_path):
    with open(file_path, mode='r') as file:
        reader = csv.DictReader(file)
        return [row for row in reader]

# Read devices and commands from CSV files
devices = read_csv('C:\\BulkSSH\\devices.csv')
commands = read_csv('C:\\BulkSSH\\poly_profilebackup.csv')

# Ensure the output directory exists
output_directory = 'C:/EndpointBackups'
os.makedirs(output_directory, exist_ok=True)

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

        # Create log file with the current date and time in the specified directory
        log_filename = os.path.join(output_directory, f"{device['host']}_backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.profile")
        with open(log_filename, 'w', encoding='utf-8') as log_file:
            # Execute commands
            start_logging = False
            log_content = []
            for cmd in commands:
                output = connection.send_command_timing(cmd['command'])
                if "-> exportprofile started" in output:
                    start_logging = True
                    # Remove the line and any preceding text
                    output = output.split("-> exportprofile started", 1)[1]
                if start_logging:
                    # Filter out the specified lines
                    output_lines = output.splitlines()
                    filtered_output = "\n".join(line for line in output_lines if not line.startswith(('Executed on', 'Output:')))
                    log_content.append(filtered_output)
                print(f"Executed on {device['host']}: {cmd['command']}")
                print(f"Output:\n{output}")

            # Write the filtered log content to the file
            log_file.write("\n".join(log_content).lstrip())

        # Disconnect
        connection.disconnect()
        print(f"Disconnected from {device['host']}")

    except Exception as e:
        print(f"Failed to process {device['host']}: {e}")