// The offline ping queue — a local SQLite DB managed by drift.
//
// WHY SQLITE (drift) AND NOT HIVE / SharedPreferences  (your interview answer):
//   We need a QUEUE with three guarantees:
//     1. ORDER  — pings must replay in the order captured (id AUTOINCREMENT gives a
//        monotonic sequence; we drain ORDER BY id ASC).
//     2. ATOMICITY — draining N pings and deleting them must be all-or-nothing so a
//        crash mid-sync can't lose or duplicate data. SQLite transactions give this.
//     3. DEDUP — a UNIQUE client_id prevents enqueuing the same ping twice.
//   Hive is a key-value store: no ordering guarantee, no transactional batch.
//   SharedPreferences is for tiny settings, not a write-ahead queue.
//
// After editing this file, regenerate the codegen part:
//   dart run build_runner build --delete-conflicting-outputs
import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:sqlite3_flutter_libs/sqlite3_flutter_libs.dart';
import 'dart:io';

part 'database.g.dart';

/// One queued GPS fix waiting to be synced to the backend.
class PingQueue extends Table {
  // Autoincrement => the natural ordering of capture. We drain in this order.
  IntColumn get id => integer().autoIncrement()();

  // The idempotency key sent to the server. UNIQUE so we never queue a dup.
  TextColumn get clientId => text().unique()();

  RealColumn get latitude => real()();
  RealColumn get longitude => real()();

  // When the phone captured the fix (sent to the server as recorded_at).
  DateTimeColumn get recordedAt => dateTime()();

  // When we enqueued it locally (debugging / metrics).
  DateTimeColumn get createdAt => dateTime().withDefault(currentDateAndTime)();
}

@DriftDatabase(tables: [PingQueue])
class AppDatabase extends _$AppDatabase {
  AppDatabase() : super(_openConnection());

  @override
  int get schemaVersion => 1;

  // ── Queue operations ──────────────────────────────────────────────────────

  /// Add a ping to the tail of the queue. Ignores conflicts so a re-enqueue of
  /// the same client_id is a harmless no-op (idempotent locally too).
  Future<void> enqueue(PingQueueCompanion ping) async {
    await into(pingQueue).insert(ping, mode: InsertMode.insertOrIgnore);
  }

  /// Oldest-first batch to drain. We cap the batch so a huge backlog after a long
  /// offline stretch syncs in chunks instead of one giant request.
  Future<List<PingQueueData>> pending({int limit = 100}) {
    return (select(pingQueue)
          ..orderBy([(t) => OrderingTerm.asc(t.id)])
          ..limit(limit))
        .get();
  }

  /// Remove pings the server has confirmed (accepted OR duplicate — both are
  /// safe to drop). Done in ONE transaction => atomic.
  Future<void> removeByClientIds(List<String> clientIds) async {
    if (clientIds.isEmpty) return;
    await (delete(pingQueue)..where((t) => t.clientId.isIn(clientIds))).go();
  }

  Future<int> queueLength() async {
    final count = pingQueue.id.count();
    final row = await (selectOnly(pingQueue)..addColumns([count])).getSingle();
    return row.read(count) ?? 0;
  }
}

LazyDatabase _openConnection() {
  return LazyDatabase(() async {
    // Load native sqlite3 (needed on some Android devices) and place the DB file
    // in the app's documents dir so it survives app restarts.
    await applyWorkaroundToOpenSqlite3OnOldAndroidVersions();
    final dir = await getApplicationDocumentsDirectory();
    final file = File(p.join(dir.path, 'fieldops_queue.sqlite'));
    return NativeDatabase.createInBackground(file);
  });
}
