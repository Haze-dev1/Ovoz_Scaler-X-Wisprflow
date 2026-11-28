import tempfile
import unittest
from pathlib import Path

from test_dialogue import Call
from test_records import BASE, CREATE, server


class DashboardTest(unittest.TestCase):
    def test_demo_actions_and_morning_replay_are_durable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'dashboard.sqlite3'
            with server(path) as http:
                for day in ('2000-01-01', '2099-01-01'):
                    request = BASE | {'local_date': day, 'origin': 'scenario', 'scenario_run_id': day}
                    run = http(CREATE, 201, body=request, key=day)
                    self.assertEqual(http(CREATE, 201, body=request, key=day), run)
                    saved = http(f'{CREATE}/{run["id"]}')
                    self.assertEqual(len(saved['doses']), 3)
                    self.assertNotIn('after dinner', [dose['routine'] for dose in saved['doses']])
                    self.assertEqual(saved['attempts'][0]['due_at'], f'{day}T03:30:00Z')
                    manual = http(CREATE, 201, body=BASE | {'origin': 'manual', 'local_date': day}, key=f'manual-{day}')
                    self.assertEqual(len(http(f'{CREATE}/{manual["id"]}')['doses']), 4 if day.startswith('2000') else 0)

                warning = Call(http, 23)
                self.assertEqual(warning.start()['step'], 'consent')
                warning.turn('yes')
                warning.turn('no')
                warning.turn('missed_reason', reason='ran_out')
                warning.turn('disconnect')
                task, = http('/api/tasks')
                complete = f'/api/tasks/{task["id"]}/complete'
                http(complete, 422, body={'note': '   '})
                http(complete, 422, body={'note': 'visit', 'actor': 'someone else'})
                completed = http(complete, body={'note': ' Synthetic visit. '})
                self.assertEqual((completed['completed_by'], completed['completion_note']), ('demo-asha', 'Synthetic visit.'))
                self.assertEqual(http(complete, body={'note': 'Synthetic visit.'}), completed)
                http(complete, 409, body={'note': 'A different note'})

                red = Call(http, 24)
                other = Call(http, 25)
                for call in (red, other):
                    self.assertEqual(call.start()['step'], 'dose')
                    call.turn('red_symptom', symptom='chest_pain')
                    self.assertIsNone(call.read()['ended_at'])
                    call.turn('disconnect')
                ids = {incident['check_in_id']: incident['id'] for incident in http('/api/incidents')}
                red_id, other_id = ids[red.detail.split('/')[-1]], ids[other.detail.split('/')[-1]]
                base = f'/api/incidents/{red_id}'
                http(base + '/resolve', 409, body={})
                http('/api/incidents/' + '0' * 32 + '/resolve', 404, body={})
                ack = http(base + '/acknowledge', body={})
                self.assertIsNone(ack['resolution'])
                resolved = http(base + '/resolve', body={})
                self.assertEqual(resolved['acknowledgement'], ack['acknowledgement'])
                self.assertEqual(resolved['resolution']['actor'], 'demo-doctor')
                self.assertEqual(http(base + '/resolve', body={}), resolved)

            with server(path) as http:
                self.assertEqual(http('/api/tasks'), [completed])
                incidents = {incident['id']: incident for incident in http('/api/incidents')}
                self.assertEqual(incidents[red_id], resolved)
                self.assertIsNone(incidents[other_id]['acknowledgement'])
                self.assertIsNone(incidents[other_id]['resolution'])


if __name__ == '__main__':
    unittest.main()
