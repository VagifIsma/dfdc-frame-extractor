// Native sampler adapted from the original frameFlter.cpp.
// Python schedules clips across threads and handles metadata and publication.
#include <cstdint>
#include <filesystem>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <string>

#include <opencv2/imgcodecs.hpp>
#include <opencv2/videoio.hpp>
#include <pybind11/pybind11.h>

namespace py = pybind11;
namespace fs = std::filesystem;

void extract(const std::string& path, const std::string& folder,
             int stride, int limit) {
    if (stride <= 0 || limit <= 0)
        throw std::invalid_argument("Stride and limit must be positive");

    cv::VideoCapture cap(path);
    if (!cap.isOpened())
        throw std::runtime_error("Cannot open clip");
    const auto expected = static_cast<std::int64_t>(cap.get(cv::CAP_PROP_FRAME_COUNT));
    cv::Mat frame;
    int extracted = 0;
    for (std::int64_t index = 0; extracted < limit; ++index) {
        if (!cap.read(frame)) {
            if (index == 0 || index < expected)
                throw std::runtime_error("Incomplete clip");
            break;
        }
        if (index % stride != 0)
            continue;
        std::ostringstream name;
        name << "frame_" << std::setfill('0') << std::setw(4) << index << ".png";
        const auto output = fs::path(folder) / name.str();
        if (!cv::imwrite(output.string(), frame))
            throw std::runtime_error("PNG write failed");
        ++extracted;
    }
}

PYBIND11_MODULE(_frames, module) {
    module.attr("opencv_version") = CV_VERSION;
    module.def("extract", &extract, py::call_guard<py::gil_scoped_release>());
}
