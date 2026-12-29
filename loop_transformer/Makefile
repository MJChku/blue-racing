# Builds the game: `make -j` with the compiler and make of Apple's command line tools, or those of Linux. Only what changed is compiled again.
OUT ?= .cache/native
CXX ?= c++
FLAGS = -std=c++17 -O2 -ffp-contract=off -fno-math-errno -Wall -Wextra -fPIC -fvisibility=hidden -pthread
UNITS = $(filter-out %/main.cpp $(wildcard game/*/test_*.cpp),$(wildcard game/*.cpp game/*/*.cpp game/*/*/*.cpp))
OBJECTS = $(UNITS:%.cpp=$(OUT)/%.o)
CAR = $(filter $(OUT)/game/bridge_car.o $(OUT)/game/car/%,$(OBJECTS))
STAMPED = $(sort $(wildcard engine/*.cpp engine/*.hpp engine/*.def physics/*.cpp physics/*.hpp game/drive/*.cpp game/drive/*.hpp game/track/*.cpp game/track/*.hpp))
SHARED = $(if $(filter Darwin,$(shell uname)),-dynamiclib -undefined dynamic_lookup,-shared)

# For now a library that the Python server loads beside the engine. It becomes a program when the server is C++ too.
$(OUT)/game.so: $(filter-out $(CAR),$(OBJECTS))
	$(CXX) $(SHARED) -pthread $^ -o $@.new && mv $@.new $@

# With the car as an assembly of parts. The garage does not use it yet, only the tests that compare it with Python: a player need not wait for it.
$(OUT)/car.so: $(OBJECTS)
	$(CXX) $(SHARED) -pthread $^ -o $@.new && mv $@.new $@

$(OUT)/%.o: %.cpp $(OUT)/stamp.hpp
	@mkdir -p $(@D)
	$(CXX) $(FLAGS) -I$(OUT) -MMD -MP -c $< -o $@

# The parts catalogue is read once at the start: it need not be fast, and is long to compile.
$(OUT)/game/car/book/%.o: FLAGS += -O1

# A driver who knows a car from trials with another engine knows nothing.
$(OUT)/stamp.hpp: $(STAMPED)
	@mkdir -p $(OUT)
	@echo "#define GAME_STAMP \"$$(cat $^ | cksum | tr ' ' '-')\"" > $@.new; if cmp -s $@.new $@; then rm $@.new; touch $@; else mv $@.new $@; fi

-include $(OBJECTS:.o=.d)
