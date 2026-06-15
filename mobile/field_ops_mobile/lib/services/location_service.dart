// Drives location capture on a fixed interval AND reacts to connectivity changes.
//
// Two triggers feed the same sync engine:
//   1. A 30s periodic timer -> capture a fresh fix + drain the queue.
//   2. A connectivity stream -> the moment we regain network, drain immediately
//      (don't wait up to 30s to flush a backlog built up while offline).
//
// NOTE on "background": a true always-on background tracker needs platform work
// (Android foreground service / iOS background location modes). This Timer runs
// while the app is foregrounded, which is the right scope for a portfolio demo;
// the README documents the production upgrade path.
import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';

import '../config.dart';
import '../data/location_repository.dart';

class LocationService {
  LocationService(this._repo);
  final LocationRepository _repo;

  Timer? _timer;
  StreamSubscription<List<ConnectivityResult>>? _connSub;

  void start() {
    // Periodic capture + sync.
    _timer = Timer.periodic(AppConfig.pingInterval, (_) => _repo.captureAndSync());

    // Reconnect-triggered drain: when we go from offline -> online, flush now.
    _connSub = Connectivity().onConnectivityChanged.listen((results) {
      final online = results.any((r) => r != ConnectivityResult.none);
      if (online) {
        _repo.syncPending(); // drain whatever queued up while offline
      }
    });
  }

  void stop() {
    _timer?.cancel();
    _connSub?.cancel();
    _timer = null;
    _connSub = null;
  }
}
