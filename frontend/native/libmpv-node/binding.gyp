{
  "targets": [
    {
      "target_name": "libmpv_node",
      "cflags!": ["-fno-exceptions"],
      "cflags_cc!": ["-fno-exceptions"],
      "xcode_settings": {
        "GCC_ENABLE_CPP_EXCEPTIONS": "YES",
        "CLANG_CXX_LIBRARY": "libc++",
        "MACOSX_DEPLOYMENT_TARGET": "10.15"
      },
      "msvs_settings": {
        "VCCLCompilerTool": {
          "ExceptionHandling": 1
        }
      },
      "sources": [
        "src/mpv_player.cpp",
        "src/mpv_render.cpp",
        "src/addon.cpp"
      ],
      "include_dirs": [
        "<!@(node -p \"require('node-addon-api').include\")"
      ],
      "defines": [
        "NAPI_DISABLE_CPP_EXCEPTIONS"
      ],
      "conditions": [
        ["OS=='mac'", {
          "include_dirs": [
            "/opt/homebrew/include",
            "/usr/local/include"
          ],
          "libraries": [
            "-L/opt/homebrew/lib",
            "-L/usr/local/lib",
            "-lmpv"
          ],
          "xcode_settings": {
            "OTHER_LDFLAGS": [
              "-Wl,-rpath,@loader_path",
              "-Wl,-rpath,@loader_path/../lib"
            ]
          }
        }],
        ["OS=='win'", {
          "include_dirs": [
            "deps/mpv/include"
          ],
          "libraries": [
            "-l<(module_root_dir)/deps/mpv/lib/mpv.lib"
          ],
          "copies": [{
            "destination": "<(module_root_dir)/build/Release",
            "files": [
              "<(module_root_dir)/deps/mpv/bin/mpv-1.dll"
            ]
          }]
        }],
        ["OS=='linux'", {
          "cflags": [
            "<!@(pkg-config --cflags mpv)"
          ],
          "libraries": [
            "<!@(pkg-config --libs mpv)"
          ]
        }]
      ]
    }
  ]
}
