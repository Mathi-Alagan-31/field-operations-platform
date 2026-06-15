// Task repository: fetch + update via the authenticated Dio client.
import '../models/task.dart';
import 'api_client.dart';

class TaskRepository {
  TaskRepository(this._api);
  final ApiClient _api;

  Future<List<Task>> fetchTasks() async {
    final res = await _api.dio.get('/tasks');
    return (res.data as List)
        .map((j) => Task.fromJson(j as Map<String, dynamic>))
        .toList();
  }

  Future<Task> updateStatus(int taskId, String status) async {
    final res = await _api.dio.patch('/tasks/$taskId/status', data: {'status': status});
    return Task.fromJson(res.data as Map<String, dynamic>);
  }
}
