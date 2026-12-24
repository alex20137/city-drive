#include "citydrive/Json.h"

#include <cmath>
#include <cstdlib>

namespace citydrive {

namespace {
const Json& nullValue() {
  static const Json null;  // immutable, so not state
  return null;
}
constexpr int kMaxDepth = 64;
constexpr double kPow10[] = {1e0,  1e1,  1e2,  1e3,  1e4,  1e5,  1e6,  1e7,  1e8,  1e9,  1e10, 1e11,
                             1e12, 1e13, 1e14, 1e15, 1e16, 1e17, 1e18, 1e19, 1e20, 1e21, 1e22};
}  // namespace

const Json& Json::operator[](std::string_view key) const {
  for (const auto& m : members_)
    if (m.first == key) return m.second;
  return nullValue();
}

const Json& Json::operator[](std::size_t index) const { return index < items_.size() ? items_[index] : nullValue(); }

int64_t Json::integer(int64_t fallback) const {
  const double v = num(static_cast<double>(fallback));
  return v > -9.0e15 && v < 9.0e15 ? static_cast<int64_t>(v) : fallback;
}

bool Json::truthy() const {
  switch (type_) {
    case Type::Null: return false;
    case Type::Bool:
    case Type::Number: return number_ != 0 && number_ == number_;
    case Type::String: return !string_.empty();
    default: return true;
  }
}

class JsonParser {
 public:
  JsonParser(std::string_view text, std::string& error) : t_(text), error_(error) {}

  bool document(Json& out) {
    if (t_.substr(0, 3) == "\xEF\xBB\xBF") i_ = 3;
    if (!value(out, 0)) return false;
    space();
    return i_ == t_.size() || fail("unexpected text after the document");
  }

 private:
  bool fail(const char* what) {
    if (error_.empty()) error_ = std::string("JSON: ") + what + " at byte " + std::to_string(i_);
    return false;
  }
  char peek() const { return i_ < t_.size() ? t_[i_] : '\0'; }
  void space() {
    while (i_ < t_.size() && (t_[i_] == ' ' || t_[i_] == '\n' || t_[i_] == '\r' || t_[i_] == '\t')) ++i_;
  }
  bool literal(std::string_view word) {
    if (t_.substr(i_, word.size()) != word) return fail("unknown word");
    i_ += word.size();
    return true;
  }

  bool value(Json& out, int depth) {
    if (depth > kMaxDepth) return fail("nested too deeply");
    space();
    switch (peek()) {
      case '{': return object(out, depth);
      case '[': return array(out, depth);
      case '"': out.type_ = Json::Type::String; return string(out.string_);
      case 't': out.type_ = Json::Type::Bool; out.number_ = 1; return literal("true");
      case 'f': out.type_ = Json::Type::Bool; out.number_ = 0; return literal("false");
      case 'n': out.type_ = Json::Type::Null; return literal("null");
      default: out.type_ = Json::Type::Number; return number(out.number_);
    }
  }

  bool object(Json& out, int depth) {
    out.type_ = Json::Type::Object;
    ++i_;
    space();
    if (peek() == '}') { ++i_; return true; }
    for (;;) {
      space();
      if (peek() != '"') return fail("expected a key");
      auto& member = out.members_.emplace_back();
      if (!string(member.first)) return false;
      space();
      if (peek() != ':') return fail("expected ':'");
      ++i_;
      if (!value(member.second, depth + 1)) return false;
      space();
      const char c = peek();
      ++i_;
      if (c == '}') return true;
      if (c != ',') { --i_; return fail("expected ',' or '}'"); }
    }
  }

  bool array(Json& out, int depth) {
    out.type_ = Json::Type::Array;
    ++i_;
    space();
    if (peek() == ']') { ++i_; return true; }
    for (;;) {
      if (!value(out.items_.emplace_back(), depth + 1)) return false;
      space();
      const char c = peek();
      ++i_;
      if (c == ']') return true;
      if (c != ',') { --i_; return fail("expected ',' or ']'"); }
    }
  }

  bool hex4(uint32_t& code) {
    if (i_ + 4 > t_.size()) return fail("cut-off escape");
    code = 0;
    for (int k = 0; k < 4; ++k) {
      const char c = t_[i_++];
      const int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
      if (d < 0) return fail("bad escape");
      code = code * 16 + static_cast<uint32_t>(d);
    }
    return true;
  }

  static void utf8(std::string& out, uint32_t c) {
    if (c < 0x80) out += static_cast<char>(c);
    else if (c < 0x800) { out += static_cast<char>(0xC0 | (c >> 6)); out += static_cast<char>(0x80 | (c & 63)); }
    else if (c < 0x10000) {
      out += static_cast<char>(0xE0 | (c >> 12)); out += static_cast<char>(0x80 | ((c >> 6) & 63)); out += static_cast<char>(0x80 | (c & 63));
    } else {
      out += static_cast<char>(0xF0 | (c >> 18)); out += static_cast<char>(0x80 | ((c >> 12) & 63));
      out += static_cast<char>(0x80 | ((c >> 6) & 63)); out += static_cast<char>(0x80 | (c & 63));
    }
  }

  bool string(std::string& out) {
    ++i_;
    for (;;) {
      if (i_ >= t_.size()) return fail("cut-off string");
      const char c = t_[i_++];
      if (c == '"') return true;
      if (c != '\\') { out += c; continue; }
      if (i_ >= t_.size()) return fail("cut-off string");
      const char e = t_[i_++];
      switch (e) {
        case 'n': out += '\n'; break;
        case 't': out += '\t'; break;
        case 'r': out += '\r'; break;
        case 'b': out += '\b'; break;
        case 'f': out += '\f'; break;
        case '"': case '\\': case '/': out += e; break;
        case 'u': {
          uint32_t a = 0, b = 0;
          if (!hex4(a)) return false;
          if (a >= 0xD800 && a < 0xDC00 && t_.substr(i_, 2) == "\\u") {
            i_ += 2;
            if (!hex4(b)) return false;
            a = b >= 0xDC00 && b < 0xE000 ? 0x10000 + ((a - 0xD800) << 10) + (b - 0xDC00) : 0xFFFD;
          } else if (a >= 0xD800 && a < 0xE000) {
            a = 0xFFFD;
          }
          utf8(out, a);
          break;
        }
        default: return fail("bad escape");
      }
    }
  }

  bool digit() const { return i_ < t_.size() && t_[i_] >= '0' && t_[i_] <= '9'; }

  bool number(double& out) {
    const std::size_t start = i_;
    const bool negative = peek() == '-';
    if (negative) ++i_;
    if (!digit()) return fail("unexpected character");
    uint64_t mantissa = 0;
    int digits = 0, scale = 0;
    const auto take = [&](bool fraction) {
      while (digit()) {
        const int d = t_[i_++] - '0';
        if (mantissa || d) ++digits;
        if (digits <= 18) mantissa = mantissa * 10 + static_cast<uint64_t>(d);
        if (fraction) --scale;
      }
    };
    take(false);
    if (peek() == '.') {
      ++i_;
      if (!digit()) return fail("bad number");
      take(true);
    }
    if (peek() == 'e' || peek() == 'E') {
      ++i_;
      const bool down = peek() == '-';
      if (peek() == '-' || peek() == '+') ++i_;
      if (!digit()) return fail("bad number");
      int exponent = 0;
      while (digit()) { const int d = t_[i_++] - '0'; if (exponent < 10000) exponent = exponent * 10 + d; }
      scale += down ? -exponent : exponent;
    }
    // Up to 15 digits and a small power of ten are both exact doubles, so one operation rounds correctly.
    if (digits <= 15 && scale >= -22 && scale <= 22) {
      const double m = static_cast<double>(mantissa);
      out = scale < 0 ? m / kPow10[-scale] : m * kPow10[scale];
      if (negative) out = -out;
    } else {
      const std::string copy(t_.substr(start, i_ - start));
      out = std::strtod(copy.c_str(), nullptr);
    }
    return true;
  }

  std::string_view t_;
  std::string& error_;
  std::size_t i_ = 0;
};

bool Json::parse(std::string_view text, Json& out, std::string& error) {
  out = Json();
  error.clear();
  return JsonParser(text, error).document(out);
}

}  // namespace citydrive
