# Convenience wrapper; build.py does the work. See README.md.
all:
	python3 build.py --preview

clean:
	rm -rf build dist

.PHONY: all clean
