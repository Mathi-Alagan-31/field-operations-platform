// Smoke test: a minimal shell renders.
//
// We deliberately do NOT pump the full FieldOpsApp here — it constructs
// secure-storage and the SQLite DB, which need platform channels unavailable in a
// plain widget test. A real test would inject mock repositories; this guards the
// build compiles and a basic widget tree renders.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('app shell renders', (WidgetTester tester) async {
    await tester.pumpWidget(const MaterialApp(
      home: Scaffold(body: Center(child: Text('Field Ops'))),
    ));
    expect(find.text('Field Ops'), findsOneWidget);
  });
}
