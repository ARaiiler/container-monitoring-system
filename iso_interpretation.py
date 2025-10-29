# ISO 6346 Complete Decoder

# Length codes (first character)
length_map = {
    '1': '10 ft (3,048 mm)',
    '2': '20 ft (6,096 mm)',
    '3': '30 ft (9,144 mm)',
    '4': '40 ft (12,192 mm)',
    'B': '24 ft (7,315 mm)',
    'C': '24 ft 6 in (7,468 mm)',
    'G': '41 ft (12,497 mm)',
    'H': '43 ft (13,106 mm)',
    'L': '45 ft (13,716 mm)',
    'M': '48 ft (14,630 mm)',
    'N': '49 ft (14,935 mm)'
}

# Height codes (second character)
height_map = {
    '0': '8 ft (2,438 mm)',
    '2': '8 ft 6 in (2,591 mm)',
    '4': '9 ft (2,743 mm)',
    '5': '9 ft 6 in (2,896 mm)',
    '6': '> 9 ft 6 in (2,896 mm)',
    '8': '4 ft 3 in (1,295 mm)',
    '9': '<= 4 ft (1,219 mm)',
    'C': '8 ft 6 in (2,591 mm)',
    'D': '9 ft (2,743 mm)',
    'E': '9 ft 6 in (2,896 mm)',
    'F': '> 9 ft 6 in (2,896 mm)'
}

# ISO Type Codes (third and fourth characters)
type_map = {
    'G0': 'General - Openings at one or both ends',
    'G1': 'General - Passive vents at upper part of cargo space',
    'G2': 'General - Full openings on one or both sides',
    'G3': 'General - Partial openings on one or both sides',
    'V0': 'Fantainer - Non-mechanical, vents at lower and upper parts',
    'V2': 'Fantainer - Mechanical ventilation system internally',
    'V4': 'Fantainer - Mechanical ventilation system externally',
    'R0': 'Integral Reefer - Mechanically refrigerated',
    'R1': 'Integral Reefer - Refrigerated and heated',
    'R2': 'Integral Reefer - Self-powered mechanically refrigerated',
    'R3': 'Integral Reefer - Self-powered refrigerated and heated',
    'H0': 'Refrigerated/heated external equipment; K=0.4W/M2.K',
    'H1': 'Refrigerated/heated internal equipment',
    'H2': 'Refrigerated/heated external equipment; K=0.7W/M2.K',
    'H5': 'Insulated - K=0.4W/M2.K',
    'H6': 'Insulated - K=0.7W/M2.K',
    'U0': 'Open Top - Openings at one or both ends',
    'U1': 'Open Top - Removable top members in end frames',
    'U2': 'Open Top - Openings at ends and sides',
    'U3': 'Open Top - Removable top members in end frames',
    'U4': 'Open Top - Partial/full openings on sides',
    'U5': 'Open Top - Complete, fixed side and end walls',
    'T0': 'Tank - Non-dangerous liquids, min pressure 0.45 bar',
    'T1': 'Tank - Non-dangerous liquids, min pressure 1.50 bar',
    'T2': 'Tank - Non-dangerous liquids, min pressure 2.65 bar',
    'T3': 'Tank - Dangerous liquids, min pressure 1.50 bar',
    'T4': 'Tank - Dangerous liquids, min pressure 2.65 bar',
    'T5': 'Tank - Dangerous liquids, min pressure 4.00 bar',
    'T6': 'Tank - Dangerous liquids, min pressure 6.00 bar',
    'T7': 'Tank - Gases, min pressure 9.10 bar',
    'T8': 'Tank - Gases, min pressure 22.00 bar',
    'T9': 'Tank - Gases, pressure TBD',
    'B0': 'Bulk - Closed',
    'B1': 'Bulk - Airtight',
    'B3': 'Bulk - Horizontal discharge, test pressure 1.50 bar',
    'B4': 'Bulk - Horizontal discharge, test pressure 2.65 bar',
    'B5': 'Bulk - Tipping discharge, test pressure 1.50 bar',
    'B6': 'Bulk - Tipping discharge, test pressure 2.65 bar',
    'P0': 'Flat or Bolster - Plain platform',
    'P1': 'Flat or Bolster - Two complete and fixed ends',
    'P2': 'Flat or Bolster - Fixed posts',
    'P3': 'Flat or Bolster - Folding complete end structure',
    'P4': 'Flat or Bolster - Folding posts',
    'P5': 'Flat or Bolster - Skeletal open top, open ends',
    'S0': 'Livestock carrier',
    'S1': 'Automobile carrier',
    'S2': 'Live fish carrier'
}

def decode_iso(code):
    if len(code) < 4:
        return "Invalid code"
    
    # First two chars = size (length + height)
    length = length_map.get(code[0], 'Unknown length')
    height = height_map.get(code[1], 'Unknown height')
    
    # Last two chars = type
    type_description = type_map.get(code[2:], 'Unknown type')
    
    return f"ISO Code: {code}\nLength: {length}\nHeight: {height}\nType: {type_description}"