Security model: [SECURITY.md](./SECURITY.md)

## Building and testing

JMeter builds with Gradle. Use `./gradlew --quiet ...` to reduce output verbosity.

After modifying Java code, before reporting the change as done (handing
control back to the user), run `./gradlew --quiet classes style` and fix any
reported issues.

JMeter uses Gradle toolchains; JDKs are found locally or auto-provisioned. The
code targets JDK 17. To test under a specific JDK pass build parameters:

- `-PjdkTestVersion=<n>` — JDK to run **tests** with; `0` means "use the current Java"
- `-PjdkTestVendor=<vendor>` / `-PjdkTestImplementation=<impl>` — pin the vendor / VM implementation (jdkTestVersion is enough for most cases)

List every available build parameter with `./gradlew parameters`.

## Diff coverage and mutation testing

The build applies [cribro](https://github.com/cribro-dev/cribro).

After changing the Java or Kotlin sources under `src/main` of a module, run `./gradlew --quiet <project>:test`, where
`<project>` is that module's Gradle project path, such as `:src:core` for `src/core`, and act on the diff coverage
report it prints.
Once the changed lines are covered, run
`./gradlew --quiet <project>:pitestDiff -Pcribro.pitestTargetTests=<test classes>` and act on the mutants it reports;
`test` does not run it.
Mark an uncovered line that is unreachable or not worth a test with `// diff-coverage: ignore -- <reason>`; the
mutation report then lists that line's live mutants apart, so the line needs no mutant marker. Mark a mutant no caller
can observe with `// mutant: equivalent <id> -- <reason>`, where `<id>` is the text in brackets after the mutant in the
`pitestDiff` report, such as `MathMutator#2`.
Before your first measurement in a task, run `./gradlew --quiet cribro`: it prints how to read both reports and how to
write the markers.

## Review expectations

Check a change against these before handing it back. Tell the user about any you could not meet.

- For a new feature, design change or unavoidable compatibility break, tell the user it needs agreement on
  dev@jmeter.apache.org or in an issue first. Do not post there yourself.
- Keep one concern per pull request, and check for an open one on the same subject.
- Do not rename saved properties, or change defaults or file formats.
- Do not remove, rename, narrow or change the signature of a `public` or `protected` member. Keep it working and mark
  it `@Deprecated` and `@API(status = API.Status.DEPRECATED, since = "...")`, with the replacement in `@deprecated`.
- Make new members no more visible than needed. Give new public API `@since` and `@API`: `EXPERIMENTAL`, or `INTERNAL`
  if it is not meant for plugins.
- Test every behavior change. A regression test must fail without the fix, for the reason its message states.
  Assert exact values, do not depend on the machine or other tests (default charset, global properties), and do not
  change existing tests unless the change requires it.
- In comments, Javadoc and test names, state the rule. Do not narrate the code or rely on an issue number.
- Do not turn a visible error into silently wrong data.
- Add user-visible changes to `xdocs/changes.xml`, saying what users will notice, with `<pr>`, `<issue>` and
  contributor credit where known. If users must act after upgrading, list it under "Incompatible changes" and say how.
- Update `xdocs/usermanual` when a setting, property or documented behavior changes.
- Make the pull request description match the final diff and name every behavior change. Claim an issue is fixed only
  if its reported cause is confirmed, and a speedup only with a JMH benchmark (see `src/core/src/jmh`).
- Before adding a dependency, check its license and its transitive ones against
  https://www.apache.org/legal/resolved.html, then run
  `./gradlew :src:dist:verifyReleaseDependencies -PupdateExpectedJars`.
- Name the AI tool in a commit message trailer.
