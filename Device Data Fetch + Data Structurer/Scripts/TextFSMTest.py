import csv
from netmiko import ConnectHandler
import sys
import textfsm
import xlsxwriter
from datetime import datetime

# Ensure the script prints in UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

# Function to read CSV and return data
def read_csv(file_path):
    with open(file_path, mode='r') as file:
        reader = csv.DictReader(file)
        return [row for row in reader]

# Function to parse command output using TextFSM
def parse_output(template_path, output):
    with open(template_path) as template_file:
        fsm = textfsm.TextFSM(template_file)
        parsed_output = fsm.ParseText(output)
        return parsed_output, fsm.header

# Read devices and commands from CSV files
devices = read_csv('C:\\TextFSM\\devices.csv')
commands = read_csv('C:\\TextFSM\\assetcommands.csv')

# Initialize a list to store all parsed outputs
all_parsed_outputs = []
headers = None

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

        # Store outputs of all commands in a list
        command_outputs = []
        for cmd in commands:
            output = connection.send_command_timing(cmd['command'])
            print(f"Executed on {device['host']}: {cmd['command']}")
            print(f"Output:\n{output}")
            command_outputs.append(output.strip())

        # Combine all command outputs into a single string with clear separators
        combined_output = "\n---\n".join(command_outputs)
        print(f"Combined Output for {device['host']}:\n{combined_output}")

        # Parse combined output with TextFSM
        parsed_output, headers = parse_output('C:\\TextFSM\\AssetCollection.textfsm', combined_output)
        all_parsed_outputs.extend(parsed_output)

        # Disconnect
        connection.disconnect()
        print(f"Disconnected from {device['host']}")

    except Exception as e:
        print(f"Failed to process {device['host']}: {e}")

# Get current date and time for the filename
current_datetime = datetime.now().strftime("%Y-%m-%d %H-%M")
file_name = f'C:\\TextFSM\\assetcollection_{current_datetime}.xlsx'

# Save all combined parsed outputs to an Excel file
workbook = xlsxwriter.Workbook(file_name)
worksheet = workbook.add_worksheet()

# Write headers to the Excel file
if headers:
    for col_num, header in enumerate(headers):
        worksheet.write(0, col_num, header)

# Write data to the Excel file
for row_num, row_data in enumerate(all_parsed_outputs, start=1):
    for col_num, cell_data in enumerate(row_data):
        # Replace double quotes with an empty string
        cell_data = str(cell_data).replace('"', '')
        worksheet.write(row_num, col_num, cell_data)

workbook.close()

print(f"All Parsed Outputs have been saved to {file_name}")