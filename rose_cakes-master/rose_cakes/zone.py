"""Where we take orders from: places within about 45 minutes of Fort Kochi, checked by pincode.
To allow a new place, add its pincode here."""
import re

ZONE = {
    '682001': 'Fort Kochi', '682002': 'Mattancherry', '682003': 'Willingdon Island', '682004': 'Naval Base',
    '682005': 'Thoppumpady', '682006': 'Palluruthy', '682007': 'Kumbalangi', '682008': 'Kannamaly',
    '682009': 'Ernakulam', '682010': 'Edakochi', '682011': 'Ernakulam', '682012': 'Pachalam',
    '682013': 'Thevara', '682015': 'Perumanur', '682016': 'MG Road', '682017': 'Kaloor',
    '682018': 'Ernakulam North', '682019': 'Vyttila', '682020': 'Kadavanthra', '682025': 'Palarivattom',
    '682029': 'Willingdon Island', '682031': 'Ernakulam', '682032': 'Thammanam', '682035': 'Ernakulam',
    '682036': 'Panampilly Nagar', '682503': 'Elamkunnapuzha', '682504': 'Mulavukad', '682507': 'Mundamveli',
    '682508': 'Vypin', '682511': 'Malipuram',
}
AREAS = ('Fort Kochi, Mattancherry, Thoppumpady, Palluruthy, Kumbalangi, Willingdon Island, '
         'Ernakulam city, Kadavanthra, Vyttila, Kaloor and nearby Vypin')
OUTSIDE = ('Sorry, we can only take orders from places within about 45 minutes of Fort Kochi. '
           f'We serve {AREAS}.')


def check_pincode(value):
    """Return (six-digit pincode, error message). The error is empty when we can take the order."""
    pin = re.sub(r'\s', '', str(value or ''))
    if not re.fullmatch(r'[1-9][0-9]{5}', pin):
        return '', 'Please enter your 6-digit pincode, like 682001.'
    return pin, '' if pin in ZONE else OUTSIDE


def place(pin):
    """'Kaloor · 682017' for messages, or '' for older orders without a pincode."""
    return f'{ZONE[pin]} · {pin}' if pin in ZONE else (pin or '')
