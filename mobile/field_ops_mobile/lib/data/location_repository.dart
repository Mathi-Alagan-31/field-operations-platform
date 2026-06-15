// Location repository — the offline-first sync engine.
//
// DESIGN: write-ahead queue (a.k.a. local journal).
//   Every captured ping is written to the local SQLite queue FIRST, then we try to
//   drain the queue to the server. This gives us, in ONE code path:
//     - durability: a crash after capture never loses a ping (it's already on disk),
//     - offline tolerance: if the network is down, the drain just fails and the ping
//       waits; the next tick (or a reconnect event) retries,
//     - ordering: we drain oldest-first,
//     - exactly-once-ish delivery: the server dedups on client_id and returns
//       accepted + duplicates; we delete BOTH locally, so replays are harmless.
//
//   (Simpler alternative considered: branch on connectivity — POST directly when
//   online, queue only when offline. Rejected: two code paths, and a crash between
//   "POST started" and "POST confirmed" could drop a ping. The write-ahead log
//   collapses both cases into one durable path.)
import 'package:dio/dio.dart';
import 'package:geolocator/geolocator.dart';
import 'package:uuid/uuid.dart';

import 'api_client.dart';
import 'local/database.dart';

class LocationRepository {
  LocationRepository(this._api, this._db);

  final ApiClient _api;
  final AppDatabase _db;
  final _uuid = const Uuid();

  /// Capture one GPS fix, journal it locally, then attempt to sync the queue.
  Future<void> captureAndSync() async {
    final pos = await _currentPosition();
    if (pos == null) return; // no permission / no fix this tick

    await _db.enqueue(PingQueueCompanion.insert(
      clientId: _uuid.v4(), // idempotency key — survives replays
      latitude: pos.latitude,
      longitude: pos.longitude,
      recordedAt: DateTime.now().toUtc(),
    ));

    await syncPending();
  }

  /// Drain the local queue to the server in oldest-first batches.
  /// Safe to call any time (e.g. on a connectivity-restored event).
  Future<void> syncPending() async {
    final pending = await _db.pending(limit: 100);
    if (pending.isEmpty) return;

    try {
      final res = await _api.dio.post('/location/batch', data: {
        'pings': [
          for (final p in pending)
            {
              'latitude': p.latitude,
              'longitude': p.longitude,
              'recorded_at': p.recordedAt.toUtc().toIso8601String(),
              'client_id': p.clientId,
            }
        ],
      });

      final accepted = (res.data['accepted'] as List).cast<String>();
      final duplicates = (res.data['duplicates'] as List).cast<String>();
      // Drop accepted AND duplicates — both are confirmed-stored server-side.
      await _db.removeByClientIds([...accepted, ...duplicates]);
    } on DioException {
      // Offline or server unreachable: leave the queue intact and retry next tick.
      // This is the expected, non-exceptional offline path — swallow quietly.
    }
  }

  Future<int> queueLength() => _db.queueLength();

  Future<Position?> _currentPosition() async {
    // Ensure we have permission; geolocator handles the OS prompt flow.
    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }
    if (permission == LocationPermission.denied ||
        permission == LocationPermission.deniedForever) {
      return null;
    }
    try {
      return await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(accuracy: LocationAccuracy.high),
      );
    } catch (_) {
      return null; // no fix available right now
    }
  }
}
