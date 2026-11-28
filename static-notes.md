# Static findings (hypotheses until measured)

1. kapt runs on 10 modules / 26 source sets (build-logic.autoservice applies it to any Kotlin module).
   Kotlin sources carrying @AutoService/@Plugin exist only in core main (1 file), core test (1),
   test-services main (5). javac can process the Java annotations without kapt.
   To measure: kapt task time from --profile; prototype restricting kapt in the worktree and
   compare META-INF/services and Log4j2Plugins.dat in the outputs.
2. gradle.properties: parallel=true, no workers.max, so 8 workers on this machine. Daemon Xmx768m.
3. `build` reaches javadocJar/Dokka (Dokka worker maxHeapSize 2g) and dist archives; `check` should not.
   To verify with --dry-run.
4. Batch tests are all in :src:dist-check, so they run serially without configuration cache.
   With it they could overlap; JMX files use fixed ports (8081, 8082, 2222, 2223).
5. junit.jupiter.execution.parallel.enabled=true with no default mode: classes run sequentially
   unless annotated (3 are CONCURRENT).
