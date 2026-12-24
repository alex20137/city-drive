// Minimal JSON reader: enough for the city data files. No exceptions, no locale dependence.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace citydrive {

class Json {
 public:
  enum class Type : uint8_t { Null, Bool, Number, String, Array, Object };

  // Parses a whole document. On failure returns false and describes the problem in error.
  static bool parse(std::string_view text, Json& out, std::string& error);

  Type type() const { return type_; }
  bool isNull() const { return type_ == Type::Null; }
  bool isNumber() const { return type_ == Type::Number; }
  bool isString() const { return type_ == Type::String; }
  bool isArray() const { return type_ == Type::Array; }
  bool isObject() const { return type_ == Type::Object; }

  // Lookups never fail: a missing key or index gives a null value.
  const Json& operator[](std::string_view key) const;
  const Json& operator[](std::size_t index) const;
  std::size_t size() const { return isArray() ? items_.size() : isObject() ? members_.size() : 0; }
  const std::vector<Json>& items() const { return items_; }
  const std::vector<std::pair<std::string, Json>>& members() const { return members_; }

  double num(double fallback = 0) const { return type_ == Type::Number || type_ == Type::Bool ? number_ : fallback; }
  int64_t integer(int64_t fallback = 0) const;
  int toInt(int fallback = 0) const { return static_cast<int>(integer(fallback)); }
  bool truthy() const;  // JavaScript truthiness
  const std::string& str() const { return string_; }

 private:
  friend class JsonParser;
  Type type_ = Type::Null;
  double number_ = 0;
  std::string string_;
  std::vector<Json> items_;
  std::vector<std::pair<std::string, Json>> members_;
};

}  // namespace citydrive
