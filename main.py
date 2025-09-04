import os
from identifier_list import read_identifier_list
from insert_deadcode import insert_deadcode

def deadcode(swift_dir):
    swift_file_path = []
    for root, _, files in os.walk(swift_dir):
        for file in files:
            if file.endswith(".swift"):
                swift_file_path.append(os.path.join(root, file))
    
    read_identifier_list()

    insert_deadcode(swift_file_path)

deadcode("/Users/seunghye/no_icloud/powerup-iOS_")