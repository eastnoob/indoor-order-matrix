/** Query one eye and one target triangle through zero or more opaque quads. */
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <iostream>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <vector>
#include "visilib.h"

/** Read tightly packed xyz coordinates from the Python probe over stdin. */
int main() {
    std::array<float, 3> eye;
    std::array<float, 9> target;
    unsigned count;
    if (!(std::cin >> count)) return 2;
    for (auto& x : eye) std::cin >> x;
    for (auto& x : target) std::cin >> x;
    // Keep both buffers alive for the entire query. Visilib owns descriptions only.
    std::vector<std::array<float, 12>> vertices(count);
    const int faces[] = {0,1,2,0,2,3};
    visilib::GeometryOccluderSet scene;
    for (auto& quad : vertices) {
        for (auto& x : quad) if (!(std::cin >> x)) return 2;
        auto mesh = new visilib::GeometryTriangleMeshDescription();
        mesh->vertexCount = 4;
        mesh->faceCount = 2;
        mesh->vertexArray = quad.data();
        mesh->indexArray = faces;
        scene.addOccluder(mesh);
    }
    scene.prepare();
    // Default solver uses double arithmetic but accepts float coordinates.
    const auto start = std::chrono::steady_clock::now();
    auto r = visilib::areVisible(&scene, eye.data(), 1, target.data(), 3);
    const auto elapsed = std::chrono::steady_clock::now() - start;
    const char* labels[] = {"VISIBLE", "HIDDEN", "UNKNOWN", "FAILURE"};
    std::cout << labels[r] << " " << std::chrono::duration<double, std::micro>(elapsed).count() << std::endl;
}
