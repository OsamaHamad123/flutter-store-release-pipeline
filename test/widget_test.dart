import 'package:example_app/main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('counter starts at zero and increments', (tester) async {
    await tester.pumpWidget(const ExampleApp());
    expect(find.text('Released 0 times'), findsOneWidget);

    await tester.tap(find.byTooltip('Ship it'));
    await tester.pump();

    expect(find.text('Released 1 times'), findsOneWidget);
  });

  testWidgets('app bar shows the app name', (tester) async {
    await tester.pumpWidget(const ExampleApp());
    expect(find.widgetWithText(AppBar, 'Example App'), findsOneWidget);
  });
}
