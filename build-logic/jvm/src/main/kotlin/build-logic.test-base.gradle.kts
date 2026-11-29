/*
 * Licensed to the Apache Software Foundation (ASF) under one or more
 * contributor license agreements.  See the NOTICE file distributed with
 * this work for additional information regarding copyright ownership.
 * The ASF licenses this file to you under the Apache License, Version 2.0
 * (the "License"); you may not use this file except in compliance with
 * the License.  You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

import com.github.vlsi.gradle.dsl.configureEach
import com.github.vlsi.gradle.properties.dsl.props
import org.gradle.api.tasks.testing.Test
import org.gradle.api.tasks.testing.TestDescriptor
import org.gradle.api.tasks.testing.TestListener
import org.gradle.api.tasks.testing.TestOutputEvent
import org.gradle.api.tasks.testing.TestOutputListener
import org.gradle.api.tasks.testing.TestResult
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

plugins {
    id("java-library")
    id("build-logic.build-params")
}

dependencies {
    findProject(":src:testkit")?.let {
        testImplementation(testFixtures(it))
    }
}

tasks.configureEach<Test> {
    testLogging {
        exceptionFormat = TestExceptionFormat.FULL
    }
    // Passing tests stay silent. Output is held back and printed only for a test or class that fails
    val capturedOutput = mutableMapOf<TestDescriptor, StringBuilder>()
    val maxCapturedChars = 100_000
    addTestOutputListener(object : TestOutputListener {
        override fun onOutput(testDescriptor: TestDescriptor, outputEvent: TestOutputEvent) {
            val buffer = capturedOutput.getOrPut(testDescriptor) { StringBuilder() }
            buffer.append(outputEvent.message)
            if (buffer.length > maxCapturedChars) {
                buffer.delete(0, buffer.length - maxCapturedChars)
            }
        }
    })
    val taskPath = path
    addTestListener(object : TestListener {
        override fun beforeSuite(suite: TestDescriptor) {}
        override fun beforeTest(testDescriptor: TestDescriptor) {}

        override fun afterTest(testDescriptor: TestDescriptor, result: TestResult) {
            printOutputOnFailure(testDescriptor, result)
        }

        override fun afterSuite(suite: TestDescriptor, result: TestResult) {
            printOutputOnFailure(suite, result)
            if (suite.parent == null) {
                val status = if (result.resultType == TestResult.ResultType.FAILURE) "FAIL" else "PASS"
                logger.quiet(
                    "$status $taskPath (${result.testCount} tests, " +
                        "${result.failedTestCount} failed, ${result.skippedTestCount} skipped)"
                )
            }
        }

        private fun printOutputOnFailure(descriptor: TestDescriptor, result: TestResult) {
            val output = capturedOutput.remove(descriptor) ?: return
            if (result.resultType == TestResult.ResultType.FAILURE) {
                val name = listOfNotNull(descriptor.className, descriptor.displayName).joinToString(" ")
                logger.quiet("Output of $name:\n$output")
            }
        }
    })
    buildParameters.testJdk?.let {
        javaLauncher.convention(javaToolchains.launcherFor(it))
    }
    // Pass the property to tests
    fun passProperty(name: String, default: String? = null) {
        val value = System.getProperty(name) ?: default
        value?.let { systemProperty(name, it) }
    }
    System.getProperties().filter {
        it.key.toString().startsWith("jmeter.properties.")
    }.forEach {
        systemProperty(it.key.toString().substring("jmeter.properties.".length), it.value)
    }
    props.string("testExtraJvmArgs").trim().takeIf { it.isNotBlank() }?.let {
        jvmArgs(it.split(" ::: "))
    }
    props.string("testDisableCaching").trim().takeIf { it.isNotBlank() }?.let {
        outputs.doNotCacheIf(it) {
            true
        }
    }
    passProperty("java.awt.headless")
    passProperty("skip.test_TestDNSCacheManager.testWithCustomResolverAnd1Server")
    // Enable testing ByteBuddy with EA Java versions
    passProperty("net.bytebuddy.experimental", "true")
}
