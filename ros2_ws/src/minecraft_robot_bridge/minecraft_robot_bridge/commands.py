"""Acknowledged lights and emergency stop only. Motor speeds use wheel topics."""
from collections import OrderedDict
import json

class Commands:

    def __init__(self, transport):
        self.transport = transport
        self.results = OrderedDict()

    def result(self, ident, status, detail=''):
        value = dict(id=ident, status=status, detail=detail)
        if ident:
            self.results[ident] = value
            self.results.move_to_end(ident)
            while len(self.results) > 128:
                self.results.popitem(last=False)
        return value

    def execute(self, request, latest, received, now):
        ident = request.get('id')
        if not isinstance(ident, str) or not 1 <= len(ident) <= 80:
            return self.result(None, 'error', 'Command needs an id')
        if ident in self.results:
            return self.results[ident]
        op = request.get('op')
        try:
            if op == 'stop':
                self.transport.set_all([0.0] * 4)
                return self.result(ident, 'complete')
            if latest is None or now - received > 0.7:
                return dict(id=ident, status='waiting', detail='No fresh robot telemetry')
            if op == 'lights':
                if 'lights' not in latest.get('protocol_features', '').split(','):
                    raise ValueError('Update the Minecraft mod: headlights are not supported')
                if not isinstance(request.get('value'), bool):
                    raise ValueError('lights value must be boolean')
                with self.transport.lock:
                    self.transport.headlights = request['value']
                return self.result(ident, 'accepted')
            raise ValueError('Unknown operation: ' + str(op))
        except (ValueError, TypeError, KeyError) as ex:
            return self.result(ident, 'error', str(ex))

def decode_request(text):
    request = json.loads(text)
    if not isinstance(request, dict):
        raise ValueError('Expected a command object')
    return request
