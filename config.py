# The path to your SC2_x64 executable. This will be specific to your computer:
SC2_PATH = r"C:\Program Files (x86)\StarCraft II\Versions\Base81009\SC2_x64.exe"

# Example : SC2_PATH = r"C:\Program Files (x86)\StarCraft II\Versions\Base75025\SC2_x64.exe"

MAPS = ["InterloperTest.SC2Map"]

#Arthur flag
ARTHUR_FLAG = False

#Lukas flag - to turn off all things Lukas is working on
LUKAS_FLAG = False
LUKAS_PRINT_FLAG = False

#Lisa flag - to turn on Lisa's code
LISA_FLAG = False

#Victoria flag - For turning on Victoria's code
VICTORIA = False
VICTORIA_PRINT = False

#Daniel flag - turn on daniels code
DANIEL_FLAG = False
DANIEL_PRINT = False

MICRO_QLEARNING = {
    "learning_rate": 0.01,
    "discount_factor": 0.99,
    "epsilon_start": 1.0,
    "epsilon_end": 0.1,
    "epsilon_decay_steps": 100000,
    "action_space_size": 3 # e.g., Attack, Retreat, Wait
}

# Give resources and allows fast building, good for testing
DEBUG_CHEATS = False
# Debug prints to console
DEBUG_CONSOLE = False
# Log information such as computation time per step
# Note: The game needs to end in order for the log file to be saved! You can surrender the game.
DEBUG_LOGS = False
# Text on screen showing build order and tasks
DEBUG_TEXT = False
# Units information displayed on screen
DEBUG_UNIT = False
# Enable visual debugger
DEBUG_VISUAL = False

# How many frames between actions
FRAME_SKIP = 10

# Path to build order
# BUILD_ORDER_PATH = "builds/labs_build_order"
BUILD_ORDER_PATH = "builds/new_build_order"  #Alternative build order - For lukas testing
