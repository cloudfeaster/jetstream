# Changelog

## [2.0.0](https://github.com/cloudfeaster/jetstream/compare/v1.6.0...v2.0.0) (2027-01-01)


### ⚠ BREAKING CHANGES

* a repo whose subfolder has a sqlfluff config that changes a key jetstream sets, such as a capitalisation policy, fails jetstream check until it removes that key (dev-environment.md, "jetstream sync and jetstream check").
* a Python file that no test imports now counts as 0% covered in every folder, such as scripts/, so a repo can fall below the 80% floor until it adds tests or a dated [tool.jetstream.coverage] exception (python.md).
* a repo with a config file that overrides the settings jetstream sets in pyproject.toml, such as a pytest.ini, a .coveragerc, a setup.cfg with coverage sections, a ruff.toml in any folder with Python files, or a .gitleaks.toml, fails jetstream check until it moves those settings into the root's pyproject.toml and deletes the file (dev-environment.md, "jetstream sync and jetstream check").
* a repo with a data file, such as a PDF or CSV, tracked or in its history fails the forbid-file-types hook until it removes the file, rewrites the history or adds an exception (dev-environment.md, "Data files").

### Features

* add a forbid-file-types check to the core pack ([#266](https://github.com/cloudfeaster/jetstream/issues/266)) ([9cceb64](https://github.com/cloudfeaster/jetstream/commit/9cceb649eb97f59d92e0f9772595ea8e2f100f90))
* add a setting that monitors every CI job's network connections ([#309](https://github.com/cloudfeaster/jetstream/issues/309)) ([1774fdb](https://github.com/cloudfeaster/jetstream/commit/1774fdb00bd34c020660870592369f421c1dadc7))
* open a pull request for a stale binary pin ([#255](https://github.com/cloudfeaster/jetstream/issues/255)) ([0b34001](https://github.com/cloudfeaster/jetstream/commit/0b34001e213effee18c5aca4cd4802c5e288d047))
* open a pull request to remove a redundant prune entry ([#282](https://github.com/cloudfeaster/jetstream/issues/282)) ([7a90dc3](https://github.com/cloudfeaster/jetstream/commit/7a90dc36716ae8978c24adc07fb7f9beaa041557))
* open a pull request when the uv floor needs changing ([#279](https://github.com/cloudfeaster/jetstream/issues/279)) ([f74599c](https://github.com/cloudfeaster/jetstream/commit/f74599c203dc63f53464052cc71ec693dc55c59b))
* support Python 3.15 ([#268](https://github.com/cloudfeaster/jetstream/issues/268)) ([08317c6](https://github.com/cloudfeaster/jetstream/commit/08317c64ffa1d5759ef8861054cbfcf0b449534c))


### Bug Fixes

* audit a repo that has git or local dependencies ([#292](https://github.com/cloudfeaster/jetstream/issues/292)) ([f5f5689](https://github.com/cloudfeaster/jetstream/commit/f5f5689c758ad3637e462746b491f9856687028a))
* catch the other config files that override jetstream's settings ([1c4f3c0](https://github.com/cloudfeaster/jetstream/commit/1c4f3c0219b5e36720c74b153ccc4959b841aa59))
* check the licenses of dependencies from local folders ([#293](https://github.com/cloudfeaster/jetstream/issues/293)) ([a003650](https://github.com/cloudfeaster/jetstream/commit/a0036504c51a8fe5b24527663b2aa5d64e4c68a5))
* check the other pinned tools when one has an unexpected release tag ([#302](https://github.com/cloudfeaster/jetstream/issues/302)) ([c50a37b](https://github.com/cloudfeaster/jetstream/commit/c50a37bbe84760ece3015b9f1dbd7ad2e87db7ae))
* count untested files in folders without an __init__.py ([4cff13f](https://github.com/cloudfeaster/jetstream/commit/4cff13f5a4a7c912cb2606e1f81ccb050610b5bd))
* fail jetstream check when a config file overrides jetstream's settings ([#287](https://github.com/cloudfeaster/jetstream/issues/287)) ([1d914ab](https://github.com/cloudfeaster/jetstream/commit/1d914abb36062277d9daf65473cc01bd7fbe0f80))
* fail jetstream check when a subfolder's sqlfluff config changes jetstream's rules ([#308](https://github.com/cloudfeaster/jetstream/issues/308)) ([e102f4f](https://github.com/cloudfeaster/jetstream/commit/e102f4f817fe7155182bbda515afb057c0c840bb))
* find a photo's EXIF data after JPEG padding ([#298](https://github.com/cloudfeaster/jetstream/issues/298)) ([bc253cc](https://github.com/cloudfeaster/jetstream/commit/bc253cc05c0416f9dd41a16739686a1dad1e6672))
* find hidden files inside .well-known ([#297](https://github.com/cloudfeaster/jetstream/issues/297)) ([1f5b6d4](https://github.com/cloudfeaster/jetstream/commit/1f5b6d435012fa5778fe42583947b664ced97f2f))
* leave every dependency group out of the license check ([#301](https://github.com/cloudfeaster/jetstream/issues/301)) ([4edcc90](https://github.com/cloudfeaster/jetstream/commit/4edcc90082a9981972c391a4ba5ece9a7ebcedda))
* leave the repo as it was when jetstream sync can't finish ([#291](https://github.com/cloudfeaster/jetstream/issues/291)) ([8489733](https://github.com/cloudfeaster/jetstream/commit/84897331e37c0c2c677d66d3f62e7ae39693f76b))
* look for a jetstream release's pull request in the right place ([#304](https://github.com/cloudfeaster/jetstream/issues/304)) ([5e425fe](https://github.com/cloudfeaster/jetstream/commit/5e425fec6b41e85ce10099540f61545af64f8a9d))
* make the scripts work on macOS, and test them there in CI ([#269](https://github.com/cloudfeaster/jetstream/issues/269)) ([9e24cb0](https://github.com/cloudfeaster/jetstream/commit/9e24cb0866fcd522d17b44e749c6e9e9cf550d70))
* make VS Code's markdownlint expect 4-space nested bullets, as mado does ([#265](https://github.com/cloudfeaster/jetstream/issues/265)) ([157c3cf](https://github.com/cloudfeaster/jetstream/commit/157c3cf71e89baabf9c483efe4555fc0f2cce262))
* prune a constraint for a package nothing needs any more ([#296](https://github.com/cloudfeaster/jetstream/issues/296)) ([21fe69b](https://github.com/cloudfeaster/jetstream/commit/21fe69b02cb226b864cb7168c84936f95ee9af1f))
* raise the uv floor from 0.13.5 to 0.14.0 ([#280](https://github.com/cloudfeaster/jetstream/issues/280)) ([f1efbbe](https://github.com/cloudfeaster/jetstream/commit/f1efbbef99905fe4be300d4a4b150a9f98c70d74))
* read a site's .lycheeignore when checking its links ([#295](https://github.com/cloudfeaster/jetstream/issues/295)) ([dcc0a40](https://github.com/cloudfeaster/jetstream/commit/dcc0a40a995747ed2f02eab92906eed3b43c0d47))
* reject a Python keyword as a new repo's name ([#306](https://github.com/cloudfeaster/jetstream/issues/306)) ([ce65f1a](https://github.com/cloudfeaster/jetstream/commit/ce65f1a2f04016c825b65dee5286c84426359109))
* report a bad pyproject.toml in one line from build-redirect ([#299](https://github.com/cloudfeaster/jetstream/issues/299)) ([fe95921](https://github.com/cloudfeaster/jetstream/commit/fe95921ebffa976303873c3c6c3dbbbdb8c1a1a7))
* report a slow response in one line ([#303](https://github.com/cloudfeaster/jetstream/issues/303)) ([397eab7](https://github.com/cloudfeaster/jetstream/commit/397eab7aebe8fed64df1de6f2729697bcc6c4533))
* scan staged changes with the gitleaks hook ([#286](https://github.com/cloudfeaster/jetstream/issues/286)) ([0c335e3](https://github.com/cloudfeaster/jetstream/commit/0c335e30675cee197bdc38fb3f22ffdfec4dcc02))
* skip the update and alert sync workflows in an org that hasn't set up their Apps ([#281](https://github.com/cloudfeaster/jetstream/issues/281)) ([02b5406](https://github.com/cloudfeaster/jetstream/commit/02b5406d91e7320ddaf9e8f28677805677679bc4))
* stop dismissing the same Dependabot alert every night ([#300](https://github.com/cloudfeaster/jetstream/issues/300)) ([2f1d1d8](https://github.com/cloudfeaster/jetstream/commit/2f1d1d83bf4c6455efe9243931951ab136961250))
* stop jetstream sync from corrupting a pyproject.toml with dotted keys ([#290](https://github.com/cloudfeaster/jetstream/issues/290)) ([4e43785](https://github.com/cloudfeaster/jetstream/commit/4e43785a708a21c615b2bba1e0374ffd7a44d5d3))
* upgrade ws for CVE-2026-162250 and CVE-2026-162251 ([#283](https://github.com/cloudfeaster/jetstream/issues/283)) ([f49cedb](https://github.com/cloudfeaster/jetstream/commit/f49cedb6d4e922a4090a26189f4cc091ad2bee9d))
* upload the nightly Lighthouse reports ([#294](https://github.com/cloudfeaster/jetstream/issues/294)) ([19b5948](https://github.com/cloudfeaster/jetstream/commit/19b59487aba67493e0db35abb0e2fd2cf0bdaf75))
* use domutils 4.1.2 in a new website, for six CVEs ([#261](https://github.com/cloudfeaster/jetstream/issues/261)) ([26b9a59](https://github.com/cloudfeaster/jetstream/commit/26b9a591416fe3adb410526044555cb6944c6f49))


### Dependencies

* **deps-dev:** Bump astro ([#253](https://github.com/cloudfeaster/jetstream/issues/253)) ([8a526d9](https://github.com/cloudfeaster/jetstream/commit/8a526d94a2b16ee75e70a5c75ee56ab5f99c69bb))
* **deps-dev:** Bump astro ([#258](https://github.com/cloudfeaster/jetstream/issues/258)) ([fca721c](https://github.com/cloudfeaster/jetstream/commit/fca721c82346c15f1bfa526ef2cc0ebee3d531eb))
* **deps-dev:** Bump astro ([#274](https://github.com/cloudfeaster/jetstream/issues/274)) ([4564d18](https://github.com/cloudfeaster/jetstream/commit/4564d180abae41edb9c1acf24cebf362dcc0d62f))
* **deps:** Bump @lhci/cli ([#263](https://github.com/cloudfeaster/jetstream/issues/263)) ([2b0e85c](https://github.com/cloudfeaster/jetstream/commit/2b0e85ccc509d75a7feb353ce1fb059600f5a95f))
* **deps:** Bump filelock ([#252](https://github.com/cloudfeaster/jetstream/issues/252)) ([e8b17c5](https://github.com/cloudfeaster/jetstream/commit/e8b17c5bf0f32f960dbfe79d93e1d08440a29c8d))
* **deps:** Bump filelock ([#256](https://github.com/cloudfeaster/jetstream/issues/256)) ([280a8fa](https://github.com/cloudfeaster/jetstream/commit/280a8fa9bb0b98be9db0d68f32104788b2c13a60))
* **deps:** Bump filelock ([#270](https://github.com/cloudfeaster/jetstream/issues/270)) ([955e5cf](https://github.com/cloudfeaster/jetstream/commit/955e5cf1a8bac6d3bcb2e55f17472f6d48141315))
* **deps:** Bump googleapis/release-please-action ([#257](https://github.com/cloudfeaster/jetstream/issues/257)) ([1061a5e](https://github.com/cloudfeaster/jetstream/commit/1061a5e9264f7e236ec1b01244926831060baa65))
* **deps:** Bump pyscn ([#275](https://github.com/cloudfeaster/jetstream/issues/275)) ([f2eca9b](https://github.com/cloudfeaster/jetstream/commit/f2eca9bed99f7ccbc87eb9bd76a90366d93e4989))
* **deps:** Bump shellcheck-py from 0.11.0.1 to 0.12.0.1 in the version-updates group ([#259](https://github.com/cloudfeaster/jetstream/issues/259)) ([442c9f2](https://github.com/cloudfeaster/jetstream/commit/442c9f2991de44cb4a5813408ca6e3f0bf6c7877))
* **deps:** Bump the version-updates group across 2 directories with 1 update ([#260](https://github.com/cloudfeaster/jetstream/issues/260)) ([bcb414a](https://github.com/cloudfeaster/jetstream/commit/bcb414a7bcdcb66b806e701911ba8014bc48a145))
* **deps:** Bump the version-updates group across 2 directories with 2 updates ([#271](https://github.com/cloudfeaster/jetstream/issues/271)) ([ea1a3e2](https://github.com/cloudfeaster/jetstream/commit/ea1a3e2df55b3f3b9d8b53917caee4e915941e19))
* **deps:** Bump the version-updates group with 2 updates ([#262](https://github.com/cloudfeaster/jetstream/issues/262)) ([329efce](https://github.com/cloudfeaster/jetstream/commit/329efcef1d89b6537a002e15ed36a235b39a12ed))
* **deps:** Bump the version-updates group with 2 updates ([#264](https://github.com/cloudfeaster/jetstream/issues/264)) ([e74caf3](https://github.com/cloudfeaster/jetstream/commit/e74caf370d12982ffcd72ddb278e4c69e67cc3a8))


### Documentation

* describe the security model, its controls and the accepted risks ([#284](https://github.com/cloudfeaster/jetstream/issues/284)) ([4fb0f28](https://github.com/cloudfeaster/jetstream/commit/4fb0f28edfdae21a29ea140c78e4e597ff6dfce3))
* rewrite the README, and make org setup optional ([#272](https://github.com/cloudfeaster/jetstream/issues/272)) ([4916d50](https://github.com/cloudfeaster/jetstream/commit/4916d50ab0e851c7dd9e85fc243bd93834f369f1))
* say that Harden-Runner's audit mode can stop a job ([#310](https://github.com/cloudfeaster/jetstream/issues/310)) ([a618632](https://github.com/cloudfeaster/jetstream/commit/a618632cc6a5495fb4e5f720d15520afd0f379b7))

## [1.6.0](https://github.com/cloudfeaster/jetstream/compare/v1.5.1...v1.6.0) (2026-12-19)


### Features

* let each repo choose its Python version, or a range of them ([#250](https://github.com/cloudfeaster/jetstream/issues/250)) ([6c6c9cb](https://github.com/cloudfeaster/jetstream/commit/6c6c9cbcc57c8ab3d720af9cea3a71d817cc1e3b))

## [1.5.1](https://github.com/cloudfeaster/jetstream/compare/v1.5.0...v1.5.1) (2026-12-18)


### Bug Fixes

* run the gpu tests in one pytest-xdist worker ([#247](https://github.com/cloudfeaster/jetstream/issues/247)) ([a2a90b2](https://github.com/cloudfeaster/jetstream/commit/a2a90b29eb83945d19000a5c172edcdd1e8d421a))


### Dependencies

* **deps:** Bump googleapis/release-please-action ([#245](https://github.com/cloudfeaster/jetstream/issues/245)) ([4445bc4](https://github.com/cloudfeaster/jetstream/commit/4445bc4e2f6ef06bd6215bd23f3ac7ee9d5a7277))
* **deps:** Bump the version-updates group with 4 updates ([#244](https://github.com/cloudfeaster/jetstream/issues/244)) ([95d6664](https://github.com/cloudfeaster/jetstream/commit/95d6664b47f03f84a9cc50bb33a6a86811a32e3a))

## [1.5.0](https://github.com/cloudfeaster/jetstream/compare/v1.4.2...v1.5.0) (2026-12-18)


### Features

* report every integration test's duration ([#241](https://github.com/cloudfeaster/jetstream/issues/241)) ([f4d2e0b](https://github.com/cloudfeaster/jetstream/commit/f4d2e0bf3538badfd36ee68892d6312a34cda8d8))
* run gpu-marked integration tests only where there is a GPU ([#242](https://github.com/cloudfeaster/jetstream/issues/242)) ([7e39c6a](https://github.com/cloudfeaster/jetstream/commit/7e39c6a53c14338af0728aadc580f3c4f9f12603))


### Bug Fixes

* bump d2 from 0.10.1 to 0.11.0 ([#237](https://github.com/cloudfeaster/jetstream/issues/237)) ([d9f542b](https://github.com/cloudfeaster/jetstream/commit/d9f542b9f3b9b0ed147258d83a1f0f2d1d079b2d))


### Dependencies

* **deps-dev:** Bump astro ([#235](https://github.com/cloudfeaster/jetstream/issues/235)) ([b098572](https://github.com/cloudfeaster/jetstream/commit/b0985727a83a632ac68e6bd78b96f744c9b99b93))
* **deps:** Bump @lhci/cli from 0.16.1 to 0.17.0 in /src/jetstream/node/lighthouse in the version-updates group ([#234](https://github.com/cloudfeaster/jetstream/issues/234)) ([023d5ab](https://github.com/cloudfeaster/jetstream/commit/023d5ab442af9723c820f399829cf27e83810e24))
* **deps:** Bump filelock ([#232](https://github.com/cloudfeaster/jetstream/issues/232)) ([83bed0d](https://github.com/cloudfeaster/jetstream/commit/83bed0d612b660df689ebe79c22249f63bd5dbfa))
* **deps:** Bump googleapis/release-please-action ([#233](https://github.com/cloudfeaster/jetstream/issues/233)) ([e13a7b3](https://github.com/cloudfeaster/jetstream/commit/e13a7b3a76021a43d7631cd77c6bc5c5a38f5138))

## [1.4.2](https://github.com/cloudfeaster/jetstream/compare/v1.4.1...v1.4.2) (2026-12-15)


### Bug Fixes

* review CVE-2026-144291 ([#230](https://github.com/cloudfeaster/jetstream/issues/230)) ([83c6036](https://github.com/cloudfeaster/jetstream/commit/83c60362e3d1672b7c2de8fac95e874a919ba960))


### Dependencies

* **deps:** Bump the version-updates group across 1 directory with 3 updates ([#229](https://github.com/cloudfeaster/jetstream/issues/229)) ([e0ad87d](https://github.com/cloudfeaster/jetstream/commit/e0ad87ddc3fc74870e00de4abfe2dc2ce7d7fd93))

## [1.4.1](https://github.com/cloudfeaster/jetstream/compare/v1.4.0...v1.4.1) (2026-12-11)


### Bug Fixes

* use css-what 8.1.0 in a new website, for three CVEs ([#225](https://github.com/cloudfeaster/jetstream/issues/225)) ([c889ee3](https://github.com/cloudfeaster/jetstream/commit/c889ee3a54cd0d6b22cda284de0d6c1c9986a8b7))


### Dependencies

* **deps:** Bump sqlfluff ([#227](https://github.com/cloudfeaster/jetstream/issues/227)) ([2b84c20](https://github.com/cloudfeaster/jetstream/commit/2b84c20e4911f4b04d1e8b1f5cf55c367bf9d7a3))
* **deps:** Bump ty from 1.0.0 to 1.1.0 in the version-updates group ([#223](https://github.com/cloudfeaster/jetstream/issues/223)) ([53af51b](https://github.com/cloudfeaster/jetstream/commit/53af51bbee295e3215f77296b17a586e6f88b5ed))

## [1.4.0](https://github.com/cloudfeaster/jetstream/compare/v1.3.0...v1.4.0) (2026-12-10)


### Features

* give major dependency updates their own pull requests ([#222](https://github.com/cloudfeaster/jetstream/issues/222)) ([a7d24d1](https://github.com/cloudfeaster/jetstream/commit/a7d24d1b87a75e6316de93fdd2a9df64cb379005))


### Bug Fixes

* jetstream-ship's clean-up step no longer deletes a branch gh already deleted ([#208](https://github.com/cloudfeaster/jetstream/issues/208)) ([21ee862](https://github.com/cloudfeaster/jetstream/commit/21ee862f81e5db610bfe561faad1963656850272))


### Performance Improvements

* make jetstream lint's setup faster ([#219](https://github.com/cloudfeaster/jetstream/issues/219)) ([e6f44bc](https://github.com/cloudfeaster/jetstream/commit/e6f44bce4574e891c91833122bd5e20bc9fdd10b))
* run the integration tests in parallel with pytest-xdist ([#221](https://github.com/cloudfeaster/jetstream/issues/221)) ([edc82c4](https://github.com/cloudfeaster/jetstream/commit/edc82c4c7150de66113a945003c0fe0cddb0acd0))


### Documentation

* say how to drop a transitive dependency in python.md ([#220](https://github.com/cloudfeaster/jetstream/issues/220)) ([746fc3d](https://github.com/cloudfeaster/jetstream/commit/746fc3d23dc157d86fbbeaced10723a8d16f9588))

## [1.3.0](https://github.com/cloudfeaster/jetstream/compare/v1.2.0...v1.3.0) (2026-12-07)


### Features

* a dated exception to the coverage floor ([#205](https://github.com/cloudfeaster/jetstream/issues/205)) ([965efed](https://github.com/cloudfeaster/jetstream/commit/965efedd892b60daf04a8e22d2f863c8d31e74e9)), closes [#200](https://github.com/cloudfeaster/jetstream/issues/200)
* install the apt packages a repo lists, in jetstream lint ([#203](https://github.com/cloudfeaster/jetstream/issues/203)) ([38481fc](https://github.com/cloudfeaster/jetstream/commit/38481fc255ee69acbd2f114e086617ec4075cc53)), closes [#199](https://github.com/cloudfeaster/jetstream/issues/199)
* let a repo that's never distributed skip the product license check ([#204](https://github.com/cloudfeaster/jetstream/issues/204)) ([28e58af](https://github.com/cloudfeaster/jetstream/commit/28e58af1c74a778b23e078e49d52496a9f5b55bf)), closes [#201](https://github.com/cloudfeaster/jetstream/issues/201)


### Bug Fixes

* review CVE-2026-144291 ([#197](https://github.com/cloudfeaster/jetstream/issues/197)) ([c21ab83](https://github.com/cloudfeaster/jetstream/commit/c21ab839d85e60aa77acab3b106b64d773f2d1ba))


### Documentation

* use the new hero logo in the README ([#195](https://github.com/cloudfeaster/jetstream/issues/195)) ([8a17ee9](https://github.com/cloudfeaster/jetstream/commit/8a17ee91aced80ee394afa20946b99f21f197cd1))

## [1.2.0](https://github.com/cloudfeaster/jetstream/compare/v1.1.0...v1.2.0) (2026-12-05)


### Features

* check how shell scripts are formatted, with shfmt ([#191](https://github.com/cloudfeaster/jetstream/issues/191)) ([eb96021](https://github.com/cloudfeaster/jetstream/commit/eb960210bab58774013cd7f0d948f5b80b518bb1))
* make VS Code's markdownlint extension check the same rules as mado ([#190](https://github.com/cloudfeaster/jetstream/issues/190)) ([50324ca](https://github.com/cloudfeaster/jetstream/commit/50324ca673839388bb294777420baebdafac5c66))


### Bug Fixes

* check assert False everywhere, and private member access outside tests ([#193](https://github.com/cloudfeaster/jetstream/issues/193)) ([9b10ee4](https://github.com/cloudfeaster/jetstream/commit/9b10ee49d3817188abc3bc3d26005c15df84c81f))
* keep git's hook variables out of the tests' git commands ([#188](https://github.com/cloudfeaster/jetstream/issues/188)) ([1bc3a20](https://github.com/cloudfeaster/jetstream/commit/1bc3a207eef50b1a827bf9b4e96bc416d0364184))
* wrap URLs in a new repo's README description, so mado passes ([#187](https://github.com/cloudfeaster/jetstream/issues/187)) ([21c64c7](https://github.com/cloudfeaster/jetstream/commit/21c64c72f3b7e8cf16c38cd4bd97852548fa5259))


### Documentation

* say which website checks the website pack leaves out, and why ([#192](https://github.com/cloudfeaster/jetstream/issues/192)) ([b8731c1](https://github.com/cloudfeaster/jetstream/commit/b8731c15f648e3e3f65009d2112a12a929e804e1))

## [1.1.0](https://github.com/cloudfeaster/jetstream/compare/v1.0.2...v1.1.0) (2026-12-05)


### Features

* a redirect pack, so another domain goes to a website's domain ([#183](https://github.com/cloudfeaster/jetstream/issues/183)) ([0375388](https://github.com/cloudfeaster/jetstream/commit/0375388b4faf5ab1e8d8e8377894976dd64ffdf0))


### Bug Fixes

* match Cloudflare's current Web Analytics snippet ([#180](https://github.com/cloudfeaster/jetstream/issues/180)) ([41ed87f](https://github.com/cloudfeaster/jetstream/commit/41ed87fff7af3accf82ba8d2b68c340506965806))
* pin filelock to 4.3.0, past its advisories ([#182](https://github.com/cloudfeaster/jetstream/issues/182)) ([da36427](https://github.com/cloudfeaster/jetstream/commit/da364278464b7b5caf447beb3048c1298b77fcbe))


### Documentation

* Cloudflare Web Analytics for websites ([#178](https://github.com/cloudfeaster/jetstream/issues/178)) ([5e16b1b](https://github.com/cloudfeaster/jetstream/commit/5e16b1ba8f23bcce7fbc44df32b4aa7f63d73713))

## [1.0.2](https://github.com/cloudfeaster/jetstream/compare/v1.0.1...v1.0.2) (2026-12-01)


### Bug Fixes

* upload the Lighthouse reports as an artifact ([#171](https://github.com/cloudfeaster/jetstream/issues/171)) ([5d68af1](https://github.com/cloudfeaster/jetstream/commit/5d68af16c982978b3bc751222c3a2439c43c7103))

## [1.0.1](https://github.com/cloudfeaster/jetstream/compare/v1.0.0...v1.0.1) (2026-11-28)


### Documentation

* mark jetstream stable and link each pack to its docs ([#167](https://github.com/cloudfeaster/jetstream/issues/167)) ([7400658](https://github.com/cloudfeaster/jetstream/commit/74006587cf311448596993f43aa685255b8bbe34))
* recommend no repo-level self-hosted runners in org setup ([#170](https://github.com/cloudfeaster/jetstream/issues/170)) ([528fbce](https://github.com/cloudfeaster/jetstream/commit/528fbce3b73c23339eca7f10f628829db0c4813e))
* spell out the custom-domain steps for a website on GitHub Pages ([#169](https://github.com/cloudfeaster/jetstream/issues/169)) ([49a7660](https://github.com/cloudfeaster/jetstream/commit/49a76604e9ed6208b1e7acf7cbf107927d35ba82))

## [1.0.0](https://github.com/cloudfeaster/jetstream/compare/v0.17.0...v1.0.0) (2026-11-27)


### Bug Fixes

* allow assert only in tests, and read a workflow's on: as a key ([#157](https://github.com/cloudfeaster/jetstream/issues/157)) ([c2b9371](https://github.com/cloudfeaster/jetstream/commit/c2b937127defce29cdd260e29892ee152b94d0b1))
* download d2 from d2lang/d2, where its repo moved ([#149](https://github.com/cloudfeaster/jetstream/issues/149)) ([76b5969](https://github.com/cloudfeaster/jetstream/commit/76b596903c9bc11de2043d6edc154c4629a3cd6a))
* escape every regex metacharacter in the site lychee maps to dist/ ([#152](https://github.com/cloudfeaster/jetstream/issues/152)) ([b799113](https://github.com/cloudfeaster/jetstream/commit/b79911321af9498714d84e94cb31dafd70ca7596))
* resolve a relative link as the deployed site would, in lychee ([#155](https://github.com/cloudfeaster/jetstream/issues/155)) ([3f2cffa](https://github.com/cloudfeaster/jetstream/commit/3f2cffa7f42e765c88845265cfad7d82fc48d0f9))


### Documentation

* attach a code security configuration to one repo only ([#150](https://github.com/cloudfeaster/jetstream/issues/150)) ([8b26088](https://github.com/cloudfeaster/jetstream/commit/8b260880de8e20143963c2eab0cf740b7057cd92))
* describe the tag rulesets as part of the org's setup ([#159](https://github.com/cloudfeaster/jetstream/issues/159)) ([c7a8ccf](https://github.com/cloudfeaster/jetstream/commit/c7a8ccff5f0a1715d8e7657ee5244496f226ba38))
* set up a site's custom domain, DNS and HTTPS on Pages ([#151](https://github.com/cloudfeaster/jetstream/issues/151)) ([cd1cc54](https://github.com/cloudfeaster/jetstream/commit/cd1cc54579f75281ef56ce73faabd9106486bdb5))


### Miscellaneous Chores

* release 1.0.0 ([#161](https://github.com/cloudfeaster/jetstream/issues/161)) ([463f915](https://github.com/cloudfeaster/jetstream/commit/463f9150d0ec5d41adab93c6b0f51314249f3886))

## [0.17.0](https://github.com/cloudfeaster/jetstream/compare/v0.16.0...v0.17.0) (2026-11-26)


### Features

* allow MIT-0 and PSF-2.0 in product dependencies ([#145](https://github.com/cloudfeaster/jetstream/issues/145)) ([9f5cdff](https://github.com/cloudfeaster/jetstream/commit/9f5cdffc213b2baebfd8c8e6431c61348ca0cd4d))
* check Python dependency licenses by SPDX ID, replacing licensecheck ([#147](https://github.com/cloudfeaster/jetstream/issues/147)) ([a0e4127](https://github.com/cloudfeaster/jetstream/commit/a0e4127f2555436bb3fb6c25b1b22c70974e9215))
* check what a website build publishes before deploying it ([#138](https://github.com/cloudfeaster/jetstream/issues/138)) ([456950a](https://github.com/cloudfeaster/jetstream/commit/456950a7dc3a98ba842823ab06dbed50f52765b2))
* sync removes pyproject keys jetstream no longer sets ([#146](https://github.com/cloudfeaster/jetstream/issues/146)) ([54bbcce](https://github.com/cloudfeaster/jetstream/commit/54bbcce26c67c59caf64dc6b8b2441a9117e183c))


### Bug Fixes

* build each pack in jetstream lint, the one required check ([#141](https://github.com/cloudfeaster/jetstream/issues/141)) ([cd505ed](https://github.com/cloudfeaster/jetstream/commit/cd505ed5406e71322b1b907fa2b559d9479e7200))
* read trivy's latest release from github.com when its org refuses the API ([#139](https://github.com/cloudfeaster/jetstream/issues/139)) ([9148145](https://github.com/cloudfeaster/jetstream/commit/9148145a40ecd8e3e00b3c2239d344400a92b74f))


### Documentation

* turn off discussions in org setup, with wikis and projects ([#148](https://github.com/cloudfeaster/jetstream/issues/148)) ([e8a9a7d](https://github.com/cloudfeaster/jetstream/commit/e8a9a7d208e9f87d0631b49677840fe5f649bedd))

## [0.16.0](https://github.com/cloudfeaster/jetstream/compare/v0.15.0...v0.16.0) (2026-11-25)


### Features

* allow OFL-1.1 for a font in a product ([#133](https://github.com/cloudfeaster/jetstream/issues/133)) ([2446c69](https://github.com/cloudfeaster/jetstream/commit/2446c691167966857d3a12debfcc2d8271d9454a))


### Bug Fixes

* check a site's Markdown pages, and read its Astro config as Astro does ([#132](https://github.com/cloudfeaster/jetstream/issues/132)) ([6bbf892](https://github.com/cloudfeaster/jetstream/commit/6bbf89211387d4410d5befb760b50c5e9fea86af))

## [0.15.0](https://github.com/cloudfeaster/jetstream/compare/v0.14.0...v0.15.0) (2026-11-25)


### Features

* check Lighthouse budgets every night, not on every pull request ([#130](https://github.com/cloudfeaster/jetstream/issues/130)) ([9ec7af1](https://github.com/cloudfeaster/jetstream/commit/9ec7af1d627df4a80042945854752ecb773caf78))
* check sites with jetstream's own @astrojs/check and TypeScript ([#122](https://github.com/cloudfeaster/jetstream/issues/122)) ([deff920](https://github.com/cloudfeaster/jetstream/commit/deff9205f7adcb8813f7381792c5b28b163880ef))
* start a new website with jetstream new-repo ([#117](https://github.com/cloudfeaster/jetstream/issues/117)) ([e36fce3](https://github.com/cloudfeaster/jetstream/commit/e36fce351c1741782a473e258216e1934338c5a9))


### Bug Fixes

* check Lighthouse budgets against the median run ([#114](https://github.com/cloudfeaster/jetstream/issues/114)) ([b16169a](https://github.com/cloudfeaster/jetstream/commit/b16169aaf9d754ff163f555a128ad343164631db))
* check the license of an npm file: dependency ([#126](https://github.com/cloudfeaster/jetstream/issues/126)) ([815b3bc](https://github.com/cloudfeaster/jetstream/commit/815b3bc995d7c78198817eae3ebbd3cf8aa157dc))
* fail a JSON file that doesn't have exactly one value ([#125](https://github.com/cloudfeaster/jetstream/issues/125)) ([7c0d7f5](https://github.com/cloudfeaster/jetstream/commit/7c0d7f504397d43a05806b05fa9e6b8ebc464773))
* fail cfg4dev.sh when one of its steps fails ([#124](https://github.com/cloudfeaster/jetstream/issues/124)) ([791e11c](https://github.com/cloudfeaster/jetstream/commit/791e11c280ad8ccde8113701bd59aa0ae99f1e3f))
* keep Dependabot off the workflows jetstream owns ([#121](https://github.com/cloudfeaster/jetstream/issues/121)) ([ed29df9](https://github.com/cloudfeaster/jetstream/commit/ed29df9fd56cf42c5923d3e0d55e9d65544a5013))
* say why a download or a script without Node failed ([#123](https://github.com/cloudfeaster/jetstream/issues/123)) ([8b6c608](https://github.com/cloudfeaster/jetstream/commit/8b6c6083d91dd8ee910e53e8e0424a4a764b7a0d))


### Documentation

* name the BSD licenses a product dependency can have ([#127](https://github.com/cloudfeaster/jetstream/issues/127)) ([4f0f2cc](https://github.com/cloudfeaster/jetstream/commit/4f0f2ccd75c6a9e3a6663960945a7e2914929e2a))

## [0.14.0](https://github.com/cloudfeaster/jetstream/compare/v0.13.0...v0.14.0) (2026-11-24)


### ⚠ BREAKING CHANGES

* a repo with "public" in [tool.jetstream] packs has to take it out, and out of cloudfeaster-jetstream's extras, before it takes this release: jetstream sync rejects a pack it doesn't know.

### Features

* remove the public pack ([#105](https://github.com/cloudfeaster/jetstream/issues/105)) ([7d0375d](https://github.com/cloudfeaster/jetstream/commit/7d0375d2628236db234d0620ee12baf343a37a1f))

## [0.13.0](https://github.com/cloudfeaster/jetstream/compare/v0.12.0...v0.13.0) (2026-11-24)


### Features

* deploy a site to GitHub Pages, once its repo turns that on ([#97](https://github.com/cloudfeaster/jetstream/issues/97)) ([96af103](https://github.com/cloudfeaster/jetstream/commit/96af103a964d217badfc11c4e579574b00084f61))


### Bug Fixes

* read every CodeRabbit review, and ask for one when it isn't automatic ([#100](https://github.com/cloudfeaster/jetstream/issues/100)) ([b7bf682](https://github.com/cloudfeaster/jetstream/commit/b7bf68287ea1defae21dab14562b4f7fe1e27fc5))


### Documentation

* harden the org in org-setup.md, as Cloudfeaster's own org is ([#99](https://github.com/cloudfeaster/jetstream/issues/99)) ([6c5999a](https://github.com/cloudfeaster/jetstream/commit/6c5999af2356b3c409cb3b59b6d55869a0167f3e))

## [0.12.0](https://github.com/cloudfeaster/jetstream/compare/v0.11.0...v0.12.0) (2026-11-23)


### Features

* check a site against jetstream's Lighthouse budgets ([#92](https://github.com/cloudfeaster/jetstream/issues/92)) ([15c0ac1](https://github.com/cloudfeaster/jetstream/commit/15c0ac1623afbd900dcca0c03994b7827086a41c))
* check a site's product dependency licenses, and hold npm to 7-day-old releases ([#90](https://github.com/cloudfeaster/jetstream/issues/90)) ([760a856](https://github.com/cloudfeaster/jetstream/commit/760a856e36af4fcd25a88a8e3f1eeb905b7270eb))
* don't have CodeRabbit review Dependabot's pull requests ([#95](https://github.com/cloudfeaster/jetstream/issues/95)) ([6c1b5d5](https://github.com/cloudfeaster/jetstream/commit/6c1b5d5f5b617f98ed59e210ba7cc551cda3d098))


### Bug Fixes

* activate the repo's own .venv in cfg4dev.sh, even when another is active ([#79](https://github.com/cloudfeaster/jetstream/issues/79)) ([807184e](https://github.com/cloudfeaster/jetstream/commit/807184ee5abb375c781112306816333d3841664a))
* check web app manifests: their JSON, and their links ([#87](https://github.com/cloudfeaster/jetstream/issues/87)) ([1847a13](https://github.com/cloudfeaster/jetstream/commit/1847a139536bc30d33ce90b03ac08784a19b10de))
* drop the basic-ftp exceptions, now that Lighthouse CI has the fixed version ([#96](https://github.com/cloudfeaster/jetstream/issues/96)) ([6078a82](https://github.com/cloudfeaster/jetstream/commit/6078a82b34f3d4c123075aa0f4a408dd00a598c5))
* scan dev dependencies with trivy, as .trivy.yaml meant to ([#86](https://github.com/cloudfeaster/jetstream/issues/86)) ([3578efc](https://github.com/cloudfeaster/jetstream/commit/3578efcd60f481226e78852704778d34e18908a1))


### Documentation

* say CC0-1.0 and BlueOak-1.0.0 aren't allowed in a product, and why ([#94](https://github.com/cloudfeaster/jetstream/issues/94)) ([cc9638b](https://github.com/cloudfeaster/jetstream/commit/cc9638bb30d50d29d4569f2b7e0415bc2bd3ebd0))
* say where a repo's own licenses go, when it has more than one ([#89](https://github.com/cloudfeaster/jetstream/issues/89)) ([a040bbb](https://github.com/cloudfeaster/jetstream/commit/a040bbb2f41c22d90c4d32b928c5b4d497f91359))

## [0.11.0](https://github.com/cloudfeaster/jetstream/compare/v0.10.0...v0.11.0) (2026-11-22)


### Features

* add the website pack's skeleton ([#72](https://github.com/cloudfeaster/jetstream/issues/72)) ([4a6895d](https://github.com/cloudfeaster/jetstream/commit/4a6895d33d04b8dff0b3566ac99ca6aa0adda587))
* check a site's links with lychee ([#74](https://github.com/cloudfeaster/jetstream/issues/74)) ([65f9a2c](https://github.com/cloudfeaster/jetstream/commit/65f9a2c37b16e71990811e7f4dcac00ff8624624))
* work through CodeRabbit's review before shipping a public repo's change ([#78](https://github.com/cloudfeaster/jetstream/issues/78)) ([be4d74f](https://github.com/cloudfeaster/jetstream/commit/be4d74f3c46d34685d3667708ae0b22891599a1c))


### Bug Fixes

* keep Node on the version in .nvmrc, in jetstream and locally ([#77](https://github.com/cloudfeaster/jetstream/issues/77)) ([ac53442](https://github.com/cloudfeaster/jetstream/commit/ac53442132c9af63abec2af00ae3d643507ff27b))


### Documentation

* use an SVG for the README's hero logo ([#75](https://github.com/cloudfeaster/jetstream/issues/75)) ([146451f](https://github.com/cloudfeaster/jetstream/commit/146451f2addd58ce4f47068ccdab9ca5157af3ba))

## [0.10.0](https://github.com/cloudfeaster/jetstream/compare/v0.9.1...v0.10.0) (2026-11-22)


### Features

* skip CodeRabbit reviews of release-please PRs ([#70](https://github.com/cloudfeaster/jetstream/issues/70)) ([0a0d832](https://github.com/cloudfeaster/jetstream/commit/0a0d83247454a9df4660cb878bf7dd6fbb73c651))

## [0.9.1](https://github.com/cloudfeaster/jetstream/compare/v0.9.0...v0.9.1) (2026-11-22)


### Bug Fixes

* stage new-repo's files before the first check, and qualify CodeRabbit's review start ([#68](https://github.com/cloudfeaster/jetstream/issues/68)) ([0237d43](https://github.com/cloudfeaster/jetstream/commit/0237d438eac5cbaab6184c857618d49825bc8491))

## [0.9.0](https://github.com/cloudfeaster/jetstream/compare/v0.8.0...v0.9.0) (2026-11-22)


### Features

* add public pack with CodeRabbit config ([#67](https://github.com/cloudfeaster/jetstream/issues/67)) ([96a1a07](https://github.com/cloudfeaster/jetstream/commit/96a1a07580aa2236ef3d71267984918b9f7fb8f9))
* check the license of every tool jetstream installs ([#66](https://github.com/cloudfeaster/jetstream/issues/66)) ([1d85c55](https://github.com/cloudfeaster/jetstream/commit/1d85c5547e12cb969f4c05b3ec4e34722e7a6853))


### Bug Fixes

* start a new repo the way the org expects: branch main, no wiki, set up for jetstream at once ([#63](https://github.com/cloudfeaster/jetstream/issues/63)) ([7bcc92f](https://github.com/cloudfeaster/jetstream/commit/7bcc92fb54278b13a4c465ccfadeedb0c80795f9))

## [0.8.0](https://github.com/cloudfeaster/jetstream/compare/v0.7.0...v0.8.0) (2026-11-21)


### Features

* add jetstream new-repo, and the jetstream-new-repo skill ([#60](https://github.com/cloudfeaster/jetstream/issues/60)) ([c9e8cc7](https://github.com/cloudfeaster/jetstream/commit/c9e8cc70a644eabb6b9142d9cbe5e1108a356692))

## [0.7.0](https://github.com/cloudfeaster/jetstream/compare/v0.6.0...v0.7.0) (2026-11-21)


### Features

* document the python pack's conventions, and allow tests beside the code ([#58](https://github.com/cloudfeaster/jetstream/issues/58)) ([716646e](https://github.com/cloudfeaster/jetstream/commit/716646e2bbd65fc693d0d1c253add0bd42a206df))

## [0.6.0](https://github.com/cloudfeaster/jetstream/compare/v0.5.0...v0.6.0) (2026-11-20)


### Features

* update jetstream with a scheduled workflow, not Dependabot ([#55](https://github.com/cloudfeaster/jetstream/issues/55)) ([ef3a3d4](https://github.com/cloudfeaster/jetstream/commit/ef3a3d4ea9e267c5e422bf742f1cbe2d121da4f1))

## [0.5.0](https://github.com/cloudfeaster/jetstream/compare/v0.4.0...v0.5.0) (2026-11-20)


### Features

* add bandit, deptry and pyscn to the python pack ([#42](https://github.com/cloudfeaster/jetstream/issues/42)) ([ebf063c](https://github.com/cloudfeaster/jetstream/commit/ebf063ceda30b7c500c01b527ad5a91935253654))
* add pip-audit and licensecheck to the python pack ([#45](https://github.com/cloudfeaster/jetstream/issues/45)) ([15267f9](https://github.com/cloudfeaster/jetstream/commit/15267f99febca01ac84c9ee506bd5449a3560ecc))
* add the python pack's part of the patch-vuln skill ([#48](https://github.com/cloudfeaster/jetstream/issues/48)) ([bdd2d13](https://github.com/cloudfeaster/jetstream/commit/bdd2d133315e4cb5efcab705dbfe8baff6852baa))
* measure coverage in the unit-tests hook for the python pack ([#44](https://github.com/cloudfeaster/jetstream/issues/44)) ([08287b3](https://github.com/cloudfeaster/jetstream/commit/08287b3121efc63506dee2c898b7db3eeb3fde94))
* prune redundant [tool.uv] constraints and cooldown overrides ([#50](https://github.com/cloudfeaster/jetstream/issues/50)) ([a79054d](https://github.com/cloudfeaster/jetstream/commit/a79054df7eeeb5b8a5a6389393272b1adc30326c))
* prune scan exceptions that no longer match a finding ([#51](https://github.com/cloudfeaster/jetstream/issues/51)) ([cfb54bf](https://github.com/cloudfeaster/jetstream/commit/cfb54bf89faa803b6425e2c03be872d67f9100f0))
* run integration tests in CI, and build python-pack packages ([#49](https://github.com/cloudfeaster/jetstream/issues/49)) ([270dcc4](https://github.com/cloudfeaster/jetstream/commit/270dcc44219bf18d4df4922abd30dcbdb5ba0f8a))
* sync Dependabot alerts with the scanners' exceptions ([#52](https://github.com/cloudfeaster/jetstream/issues/52)) ([c60be1b](https://github.com/cloudfeaster/jetstream/commit/c60be1be59f8bb9bdb1842ae0e7b26ba690fa610))


### Documentation

* say how an org and a repo set up for jetstream ([#53](https://github.com/cloudfeaster/jetstream/issues/53)) ([c42946d](https://github.com/cloudfeaster/jetstream/commit/c42946defff29830321520e7a17f5d8c8653d20f))

## [0.4.0](https://github.com/cloudfeaster/jetstream/compare/v0.3.0...v0.4.0) (2026-11-18)


### Features

* add the python pack, starting with ruff and ty ([#39](https://github.com/cloudfeaster/jetstream/issues/39)) ([b4f52cb](https://github.com/cloudfeaster/jetstream/commit/b4f52cb927beda76f8e6a487273ff5379e76e588))

## [0.3.0](https://github.com/cloudfeaster/jetstream/compare/v0.2.0...v0.3.0) (2026-11-18)


### Features

* add sqlfluff to the core pack ([#38](https://github.com/cloudfeaster/jetstream/issues/38)) ([2336329](https://github.com/cloudfeaster/jetstream/commit/233632909618ab4e09100ca0b6fc26876f4ad84b))
* add the jetstream-patch-vuln skill to the core pack ([#34](https://github.com/cloudfeaster/jetstream/issues/34)) ([a9a2728](https://github.com/cloudfeaster/jetstream/commit/a9a272852d5b82a7933e5caca4e323cbb43627d2))
* scan dependencies nightly, with jetstream's own trivy exceptions ([#33](https://github.com/cloudfeaster/jetstream/issues/33)) ([1a5f833](https://github.com/cloudfeaster/jetstream/commit/1a5f8338b1f115d467fe7a1d66e6023de3ff9858))
* ship new-feature and ship as Claude Code skills in the core pack ([#32](https://github.com/cloudfeaster/jetstream/issues/32)) ([abdb46d](https://github.com/cloudfeaster/jetstream/commit/abdb46dedf795e59ce0725bf996abbdcf698f3e8))


### Documentation

* say how to take a jetstream release that changes owned files ([#29](https://github.com/cloudfeaster/jetstream/issues/29)) ([8fd3675](https://github.com/cloudfeaster/jetstream/commit/8fd3675e87dc64f94f1f2969eb64d29a2e7291e7))
* say jetstream ships Claude Code skills, not plugins ([#35](https://github.com/cloudfeaster/jetstream/issues/35)) ([d453025](https://github.com/cloudfeaster/jetstream/commit/d45302500a7ec5fd2ef9c19550d53d96898a3cdd))

## [0.2.0](https://github.com/cloudfeaster/jetstream/compare/v0.1.3...v0.2.0) (2026-11-18)


### Features

* document why jetstream can include GPL development tools ([#27](https://github.com/cloudfeaster/jetstream/issues/27)) ([11d3799](https://github.com/cloudfeaster/jetstream/commit/11d3799751fd17715448777325dc23a8fc06423c))

## [0.1.3](https://github.com/cloudfeaster/jetstream/compare/v0.1.2...v0.1.3) (2026-11-18)


### Documentation

* say how the org rulesets protect release tags ([#25](https://github.com/cloudfeaster/jetstream/issues/25)) ([ae6d3d2](https://github.com/cloudfeaster/jetstream/commit/ae6d3d2fd921f99e7961dcf3b76bf736078b08c1))

## [0.1.2](https://github.com/cloudfeaster/jetstream/compare/v0.1.1...v0.1.2) (2026-11-17)


### Bug Fixes

* skip Dependabot's cooldown for jetstream with any extras ([#23](https://github.com/cloudfeaster/jetstream/issues/23)) ([ca5bcb2](https://github.com/cloudfeaster/jetstream/commit/ca5bcb21c811fbbf8ceef38273ad0f143e6be96d)), closes [#1](https://github.com/cloudfeaster/jetstream/issues/1)

## [0.1.1](https://github.com/cloudfeaster/jetstream/compare/v0.1.0...v0.1.1) (2026-11-17)


### Documentation

* give the release PR's real branch name ([#21](https://github.com/cloudfeaster/jetstream/issues/21)) ([bdbe260](https://github.com/cloudfeaster/jetstream/commit/bdbe2604b5fa9f788d54449871609ec77e59c8af))

## 0.1.0 (2026-11-17)


### ⚠ BREAKING CHANGES

* .jetstream/docs/core/dco.md is gone, so a repo whose CLAUDE.md imports it or whose CONTRIBUTING.md links to it must drop those lines.

### Features

* add core's VS Code, Claude Code, Dependabot and docs files ([#9](https://github.com/cloudfeaster/jetstream/issues/9)) ([d2be71e](https://github.com/cloudfeaster/jetstream/commit/d2be71ebb2ce9d9a2fb7e28387c928aefdfd65b2))
* add jetstream sync and jetstream check for the core pack ([#7](https://github.com/cloudfeaster/jetstream/issues/7)) ([c9edc9f](https://github.com/cloudfeaster/jetstream/commit/c9edc9f9cb9a2463205b073d92a4f64fbd09636b))
* add the core pack's tools, scripts and configs ([#6](https://github.com/cloudfeaster/jetstream/issues/6)) ([af50967](https://github.com/cloudfeaster/jetstream/commit/af509670f53404103244abb1aee07b3711cb1a11))
* add the generated jetstream-lint.yaml workflow ([#8](https://github.com/cloudfeaster/jetstream/issues/8)) ([3772840](https://github.com/cloudfeaster/jetstream/commit/377284013be03e9b1c34f75bfde54d4bae8b6a7d))
* add the package and repo skeleton ([#4](https://github.com/cloudfeaster/jetstream/issues/4)) ([d1f7a93](https://github.com/cloudfeaster/jetstream/commit/d1f7a933cd3db4ebde085364d22464723b62812c))
* bundle the pinned binary tools into the wheel ([#5](https://github.com/cloudfeaster/jetstream/issues/5)) ([5cc2ba3](https://github.com/cloudfeaster/jetstream/commit/5cc2ba36fe97cb389d5cabde39e6d6b7f7fd30b5))
* cut releases with release-please ([#19](https://github.com/cloudfeaster/jetstream/issues/19)) ([5614ec7](https://github.com/cloudfeaster/jetstream/commit/5614ec78e3b44232024dd1ed49d6f17e226d3c73)), closes [#1](https://github.com/cloudfeaster/jetstream/issues/1)
* remove the DCO check from core ([#18](https://github.com/cloudfeaster/jetstream/issues/18)) ([b978fe6](https://github.com/cloudfeaster/jetstream/commit/b978fe6f09b6e9d45cac5a9ce90f2a4c1bd3795c))


### Bug Fixes

* enable all shellcheck checks and fix their findings ([#14](https://github.com/cloudfeaster/jetstream/issues/14)) ([9f4a7f2](https://github.com/cloudfeaster/jetstream/commit/9f4a7f258d3277462181de95f556e0e1ddf26ca6))


### Documentation

* add core's shared docs and use them in jetstream ([#10](https://github.com/cloudfeaster/jetstream/issues/10)) ([86e9f56](https://github.com/cloudfeaster/jetstream/commit/86e9f5688c0b2cb2aac9d34cefe25ce0bcf494af))
* update README.md ([#11](https://github.com/cloudfeaster/jetstream/issues/11)) ([7a2b306](https://github.com/cloudfeaster/jetstream/commit/7a2b306c93cc147036b620bd404f5ababa81ce47))
