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

Check a change against these before opening or updating a pull request.

Scope and design:

- Discuss new features and design changes on dev@jmeter.apache.org or in an issue before writing code.
- Look for an open pull request on the same subject first.
- Keep one concern per pull request. Move unrelated fixes and workflow edits to their own pull requests.

Compatibility (plugins, scripts and existing test plans depend on JMeter):

- Do not rename saved properties or change defaults or file formats.
- Do not remove, rename, narrow or change the signature of a `public` or `protected` member. Deprecate it and
  keep it working, with `@Deprecated`, `@API(status = API.Status.DEPRECATED, since = "...")` and the replacement
  in `@deprecated`.
- If a change cannot avoid breaking compatibility, ask on dev@jmeter.apache.org first.
- Make new members no more visible than needed. Give new public API `@since` and, if it is not meant for
  plugins, `@API(status = API.Status.INTERNAL, since = "...")`.

Tests:

- Test every behavior change, or explain in the pull request why a test is not possible.
- A regression test must fail without the fix, for the reason its message states.
- Assert exact expected values, with assertions that print the actual value.
- Do not let a test depend on the machine or on other tests (default charset, global properties).
- Do not change existing tests unless the change requires it.

Code and documentation:

- In comments, Javadoc and test names, state the rule. Do not narrate the code or rely on an issue number.
- Reuse or extract existing logic instead of copying it.
- Do not turn a visible error into silently wrong data.
- `xdocs/changes.xml` entries say what users will notice and carry `<pr>`, `<issue>` where there is one, and the
  contributor's credit.
- If users, plugins or scripts can observe different behavior after upgrading, list it under
  "Incompatible changes" in `xdocs/changes.xml` and say what they need to do.
- Update `xdocs/usermanual` in the same pull request when a setting, property or behavior changes.

Pull requests:

- Make the title and description match the final diff. Name every behavior change, however small.
- Claim an issue is fixed only if the reported cause is confirmed.
- Support a performance claim with a benchmark of the code in the diff; `src/core/src/jmh` has the JMH setup.
- Before adding a dependency, check its license and those of its transitive dependencies against
  https://www.apache.org/legal/resolved.html. Regenerate the expected release list with `-PupdateExpectedJars`.
- GitHub ignores `merge=union` on `xdocs/changes.xml`: a pull request can conflict there although a local merge
  is clean. Rebase on the current `master`, without merge commits.
- Review AI-generated code yourself and name the tool in a commit message trailer. Have a native speaker check
  translations.
